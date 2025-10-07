"""
FHIR Bridge - FastAPI application for syncing CouchDB to HAPI FHIR Server
"""
import asyncio
import os
from contextlib import asynccontextmanager
from typing import Dict, Any

import structlog
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.services.couchdb_listener import CouchDBListener
from app.services.fhir_client import FHIRClient
from app.services.validator import FHIRValidator
from app.routes import patient, immunization
from app.utils.logger import setup_logging

# Load environment variables
load_dotenv()

# Setup structured logging
setup_logging()
logger = structlog.get_logger(__name__)

# Global services
couchdb_listener: CouchDBListener = None
fhir_client: FHIRClient = None
validator: FHIRValidator = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager for startup and shutdown"""
    global couchdb_listener, fhir_client, validator
    
    logger.info("Starting FHIR Bridge services...")
    
    # Initialize services
    fhir_client = FHIRClient()
    validator = FHIRValidator()
    couchdb_listener = CouchDBListener(fhir_client, validator)
    
    # Start background task for CouchDB listening
    listener_task = asyncio.create_task(couchdb_listener.listen_changes())
    
    logger.info("FHIR Bridge services started successfully")
    
    yield
    
    # Cleanup on shutdown
    logger.info("Shutting down FHIR Bridge services...")
    if couchdb_listener:
        await couchdb_listener.stop()
    listener_task.cancel()
    try:
        await listener_task
    except asyncio.CancelledError:
        pass
    logger.info("FHIR Bridge services stopped")


# Create FastAPI app
app = FastAPI(
    title="FHIR Bridge",
    description="Bridge service for syncing CouchDB to HAPI FHIR Server",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(patient.router, prefix="/api/v1", tags=["patient"])
app.include_router(immunization.router, prefix="/api/v1", tags=["immunization"])


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "FHIR Bridge API",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    try:
        # Check CouchDB connectivity
        couchdb_status = await couchdb_listener.check_couchdb_health() if couchdb_listener else False
        
        # Check FHIR Server connectivity
        fhir_status = await fhir_client.check_fhir_server_health() if fhir_client else False
        
        return {
            "status": "healthy" if couchdb_status and fhir_status else "unhealthy",
            "services": {
                "couchdb": "connected" if couchdb_status else "disconnected",
                "fhir_server": "connected" if fhir_status else "disconnected"
            },
            "listener": {
                "running": couchdb_listener.is_running if couchdb_listener else False,
                "last_seq": couchdb_listener.last_seq if couchdb_listener else None
            }
        }
    except Exception as e:
        logger.error("Health check failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Health check failed: {str(e)}")


@app.post("/sync")
async def manual_sync():
    """Manual sync endpoint to force sync all CouchDB documents"""
    try:
        if not couchdb_listener:
            raise HTTPException(status_code=500, detail="CouchDB listener not initialized")
        
        logger.info("Starting manual sync...")
        result = await couchdb_listener.manual_sync()
        
        return {
            "message": "Manual sync completed",
            "processed": result.get("processed", 0),
            "successful": result.get("successful", 0),
            "failed": result.get("failed", 0)
        }
    except Exception as e:
        logger.error("Manual sync failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Manual sync failed: {str(e)}")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
