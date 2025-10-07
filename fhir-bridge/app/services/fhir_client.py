"""
FHIR Client service for communicating with HAPI FHIR Server
"""
import os
from typing import Dict, Any, Optional, Tuple
import structlog
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

logger = structlog.get_logger(__name__)


class FHIRClient:
    """Client for communicating with HAPI FHIR Server"""
    
    def __init__(self):
        self.fhir_server_url = os.getenv("FHIR_SERVER_URL", "http://fhir-server:8080/fhir")
        self.timeout = 30.0
        self.client = httpx.AsyncClient(timeout=self.timeout)
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        await self.client.aclose()
    
    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10)
    )
    async def post_resource(self, resource: Dict[str, Any]) -> Tuple[bool, Optional[str], Optional[Dict[str, Any]]]:
        """
        Post a FHIR resource to the FHIR server
        
        Args:
            resource: The FHIR resource to post
            
        Returns:
            Tuple of (success, error_message, response_data)
        """
        try:
            resource_type = resource.get("resourceType")
            if not resource_type:
                error_msg = "Missing resourceType in resource"
                logger.error("Missing resourceType", resource=resource)
                return False, error_msg, None
            
            # Construct the endpoint URL
            endpoint = f"{self.fhir_server_url}/{resource_type}"
            
            logger.info("Posting resource to FHIR server", 
                       resource_type=resource_type,
                       endpoint=endpoint,
                       resource_id=resource.get("id"))
            
            # Make the request
            response = await self.client.post(
                endpoint,
                json=resource,
                headers={
                    "Content-Type": "application/fhir+json",
                    "Accept": "application/fhir+json"
                }
            )
            
            if response.status_code in [200, 201]:
                response_data = response.json()
                logger.info("Resource posted successfully", 
                           resource_type=resource_type,
                           resource_id=resource.get("id"),
                           fhir_id=response_data.get("id"))
                return True, None, response_data
            else:
                error_msg = f"FHIR server error: {response.status_code} - {response.text}"
                logger.error("FHIR server error", 
                           status_code=response.status_code,
                           error=error_msg,
                           resource_type=resource_type,
                           resource_id=resource.get("id"))
                return False, error_msg, None
                
        except httpx.TimeoutException:
            error_msg = "Request timeout to FHIR server"
            logger.error("FHIR server timeout", 
                        resource_type=resource.get("resourceType"),
                        resource_id=resource.get("id"))
            return False, error_msg, None
            
        except httpx.ConnectError:
            error_msg = "Connection error to FHIR server"
            logger.error("FHIR server connection error", 
                        resource_type=resource.get("resourceType"),
                        resource_id=resource.get("id"))
            return False, error_msg, None
            
        except Exception as e:
            error_msg = f"Unexpected error posting to FHIR server: {str(e)}"
            logger.error("Unexpected FHIR client error", 
                        error=error_msg,
                        resource_type=resource.get("resourceType"),
                        resource_id=resource.get("id"))
            return False, error_msg, None
    
    async def check_fhir_server_health(self) -> bool:
        """Check if FHIR server is accessible"""
        try:
            # Try to access the metadata endpoint
            response = await self.client.get(f"{self.fhir_server_url}/metadata")
            is_healthy = response.status_code == 200
            
            if is_healthy:
                logger.info("FHIR server health check passed")
            else:
                logger.warning("FHIR server health check failed", 
                              status_code=response.status_code)
            
            return is_healthy
            
        except Exception as e:
            logger.error("FHIR server health check error", error=str(e))
            return False
    
    async def get_resource(self, resource_type: str, resource_id: str) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Get a resource from the FHIR server
        
        Args:
            resource_type: The type of resource to get
            resource_id: The ID of the resource
            
        Returns:
            Tuple of (success, resource_data)
        """
        try:
            endpoint = f"{self.fhir_server_url}/{resource_type}/{resource_id}"
            
            response = await self.client.get(
                endpoint,
                headers={"Accept": "application/fhir+json"}
            )
            
            if response.status_code == 200:
                return True, response.json()
            else:
                logger.warning("Resource not found", 
                              resource_type=resource_type,
                              resource_id=resource_id,
                              status_code=response.status_code)
                return False, None
                
        except Exception as e:
            logger.error("Error getting resource", 
                        error=str(e),
                        resource_type=resource_type,
                        resource_id=resource_id)
            return False, None
    
    async def search_resources(self, resource_type: str, params: Dict[str, Any]) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Search for resources in the FHIR server
        
        Args:
            resource_type: The type of resource to search
            params: Search parameters
            
        Returns:
            Tuple of (success, search_results)
        """
        try:
            endpoint = f"{self.fhir_server_url}/{resource_type}"
            
            response = await self.client.get(
                endpoint,
                params=params,
                headers={"Accept": "application/fhir+json"}
            )
            
            if response.status_code == 200:
                return True, response.json()
            else:
                logger.warning("Search failed", 
                              resource_type=resource_type,
                              params=params,
                              status_code=response.status_code)
                return False, None
                
        except Exception as e:
            logger.error("Error searching resources", 
                        error=str(e),
                        resource_type=resource_type,
                        params=params)
            return False, None
