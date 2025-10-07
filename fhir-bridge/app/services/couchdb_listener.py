"""
CouchDB listener service for continuous sync
"""
import asyncio
import json
import os
from typing import Dict, Any, Optional, List
import structlog
import aiohttp
from aiohttp import ClientTimeout

from app.services.fhir_client import FHIRClient
from app.services.validator import FHIRValidator

logger = structlog.get_logger(__name__)


class CouchDBListener:
    """Listens to CouchDB changes feed and syncs to FHIR server"""
    
    def __init__(self, fhir_client: FHIRClient, validator: FHIRValidator):
        self.couchdb_url = os.getenv("COUCHDB_URL", "http://admin:secret@couchdb:5984")
        self.couchdb_db = os.getenv("COUCHDB_DB", "fhir_records")
        self.checkpoint_file = os.getenv("CHECKPOINT_FILE", "/app/checkpoints/last_seq.txt")
        
        self.fhir_client = fhir_client
        self.validator = validator
        
        self.session: Optional[aiohttp.ClientSession] = None
        self.is_running = False
        self.last_seq = "0"
        self._load_checkpoint()
    
    def _load_checkpoint(self) -> None:
        """Load the last sequence number from checkpoint file"""
        try:
            if os.path.exists(self.checkpoint_file):
                with open(self.checkpoint_file, 'r') as f:
                    self.last_seq = f.read().strip()
                logger.info("Loaded checkpoint", last_seq=self.last_seq)
            else:
                logger.info("No checkpoint file found, starting from beginning")
        except Exception as e:
            logger.error("Error loading checkpoint", error=str(e))
            self.last_seq = "0"
    
    def _save_checkpoint(self, seq: str) -> None:
        """Save the sequence number to checkpoint file"""
        try:
            os.makedirs(os.path.dirname(self.checkpoint_file), exist_ok=True)
            with open(self.checkpoint_file, 'w') as f:
                f.write(seq)
            self.last_seq = seq
        except Exception as e:
            logger.error("Error saving checkpoint", error=str(e), seq=seq)
    
    async def listen_changes(self) -> None:
        """Start listening to CouchDB changes feed"""
        self.is_running = True
        logger.info("Starting CouchDB changes listener", 
                   couchdb_url=self.couchdb_url,
                   database=self.couchdb_db,
                   last_seq=self.last_seq)
        
        timeout = ClientTimeout(total=30, connect=10)
        self.session = aiohttp.ClientSession(timeout=timeout)
        
        try:
            while self.is_running:
                try:
                    await self._poll_changes()
                except asyncio.CancelledError:
                    logger.info("CouchDB listener cancelled")
                    break
                except Exception as e:
                    logger.error("Error in changes listener", error=str(e))
                    await asyncio.sleep(5)  # Wait before retrying
                    
        finally:
            if self.session:
                await self.session.close()
            logger.info("CouchDB changes listener stopped")
    
    async def _poll_changes(self) -> None:
        """Poll CouchDB changes feed"""
        url = f"{self.couchdb_url}/{self.couchdb_db}/_changes"
        params = {
            "since": self.last_seq,
            "feed": "longpoll",
            "include_docs": "true",
            "timeout": 25000  # 25 seconds
        }
        
        try:
            async with self.session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    await self._process_changes(data)
                else:
                    logger.error("CouchDB changes request failed", 
                               status=response.status,
                               url=url)
                    await asyncio.sleep(5)
                    
        except asyncio.TimeoutError:
            # Long poll timeout is normal, just continue
            pass
        except Exception as e:
            logger.error("Error polling CouchDB changes", error=str(e))
            await asyncio.sleep(5)
    
    async def _process_changes(self, changes_data: Dict[str, Any]) -> None:
        """Process changes from CouchDB"""
        results = changes_data.get("results", [])
        last_seq = changes_data.get("last_seq")
        
        if not results:
            return
        
        logger.info("Processing changes", count=len(results), last_seq=last_seq)
        
        for change in results:
            try:
                await self._process_change(change)
            except Exception as e:
                logger.error("Error processing change", 
                           error=str(e),
                           change_id=change.get("id"))
        
        # Update checkpoint
        if last_seq:
            self._save_checkpoint(last_seq)
    
    async def _process_change(self, change: Dict[str, Any]) -> None:
        """Process a single change"""
        doc = change.get("doc")
        if not doc:
            return
        
        # Skip design documents and other non-FHIR documents
        if doc.get("_id", "").startswith("_design/"):
            return
        
        # Skip deleted documents
        if change.get("deleted", False):
            logger.info("Skipping deleted document", doc_id=doc.get("_id"))
            return
        
        logger.info("Processing document", 
                   doc_id=doc.get("_id"),
                   rev=doc.get("_rev"))
        
        # Validate FHIR resource
        is_valid, parsed_resource, error_msg = self.validator.validate(doc)
        
        if not is_valid:
            logger.warning("Document validation failed", 
                          doc_id=doc.get("_id"),
                          error=error_msg)
            return
        
        # Post to FHIR server
        success, fhir_error, response_data = await self.fhir_client.post_resource(doc)
        
        if success:
            logger.info("Document synced successfully", 
                       doc_id=doc.get("_id"),
                       resource_type=doc.get("resourceType"),
                       fhir_id=response_data.get("id") if response_data else None)
        else:
            logger.error("Failed to sync document", 
                        doc_id=doc.get("_id"),
                        error=fhir_error)
    
    async def manual_sync(self) -> Dict[str, int]:
        """Manually sync all documents from CouchDB"""
        logger.info("Starting manual sync")
        
        processed = 0
        successful = 0
        failed = 0
        
        try:
            # Get all documents
            url = f"{self.couchdb_url}/{self.couchdb_db}/_all_docs"
            params = {"include_docs": "true"}
            
            async with self.session.get(url, params=params) as response:
                if response.status != 200:
                    logger.error("Failed to get documents", status=response.status)
                    return {"processed": 0, "successful": 0, "failed": 0}
                
                data = await response.json()
                docs = data.get("rows", [])
                
                logger.info("Manual sync found documents", count=len(docs))
                
                for row in docs:
                    doc = row.get("doc")
                    if not doc or doc.get("_id", "").startswith("_design/"):
                        continue
                    
                    processed += 1
                    
                    # Validate and sync
                    is_valid, parsed_resource, error_msg = self.validator.validate(doc)
                    
                    if not is_valid:
                        logger.warning("Document validation failed in manual sync", 
                                     doc_id=doc.get("_id"),
                                     error=error_msg)
                        failed += 1
                        continue
                    
                    success, fhir_error, response_data = await self.fhir_client.post_resource(doc)
                    
                    if success:
                        successful += 1
                        logger.info("Document synced in manual sync", 
                                  doc_id=doc.get("_id"),
                                  resource_type=doc.get("resourceType"))
                    else:
                        failed += 1
                        logger.error("Failed to sync document in manual sync", 
                                   doc_id=doc.get("_id"),
                                   error=fhir_error)
                
                logger.info("Manual sync completed", 
                           processed=processed,
                           successful=successful,
                           failed=failed)
                
                return {
                    "processed": processed,
                    "successful": successful,
                    "failed": failed
                }
                
        except Exception as e:
            logger.error("Manual sync failed", error=str(e))
            return {"processed": processed, "successful": successful, "failed": failed}
    
    async def check_couchdb_health(self) -> bool:
        """Check if CouchDB is accessible"""
        try:
            url = f"{self.couchdb_url}/{self.couchdb_db}"
            async with self.session.get(url) as response:
                is_healthy = response.status == 200
                
                if is_healthy:
                    logger.info("CouchDB health check passed")
                else:
                    logger.warning("CouchDB health check failed", status=response.status)
                
                return is_healthy
                
        except Exception as e:
            logger.error("CouchDB health check error", error=str(e))
            return False
    
    async def stop(self) -> None:
        """Stop the listener"""
        self.is_running = False
        logger.info("Stopping CouchDB listener")
