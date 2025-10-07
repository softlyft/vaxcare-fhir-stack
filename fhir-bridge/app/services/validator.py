"""
FHIR resource validation service
"""
from typing import Dict, Any, Optional, List
import structlog
from fhir.resources.patient import Patient
from fhir.resources.immunization import Immunization
from fhir.resources.fhirabstractbase import FHIRAbstractBase
from pydantic import ValidationError

logger = structlog.get_logger(__name__)


class FHIRValidator:
    """Validates FHIR resources against R4 schema"""
    
    # Supported resource types
    SUPPORTED_RESOURCE_TYPES = {
        "Patient": Patient,
        "Immunization": Immunization
    }
    
    def __init__(self):
        self.validation_errors: List[Dict[str, Any]] = []
    
    def validate(self, document: Dict[str, Any]) -> tuple[bool, Optional[FHIRAbstractBase], Optional[str]]:
        """
        Validate a FHIR resource document
        
        Args:
            document: The FHIR resource document to validate
            
        Returns:
            Tuple of (is_valid, parsed_resource, error_message)
        """
        try:
            # Check if document has required FHIR structure
            if not self._is_fhir_document(document):
                error_msg = "Document is not a valid FHIR resource"
                logger.warning("Invalid FHIR document", error=error_msg, document_id=document.get("_id"))
                return False, None, error_msg
            
            resource_type = document.get("resourceType")
            if not resource_type:
                error_msg = "Missing resourceType in FHIR document"
                logger.warning("Missing resourceType", document_id=document.get("_id"))
                return False, None, error_msg
            
            # Check if resource type is supported
            if resource_type not in self.SUPPORTED_RESOURCE_TYPES:
                error_msg = f"Unsupported resource type: {resource_type}"
                logger.warning("Unsupported resource type", 
                             resource_type=resource_type, 
                             document_id=document.get("_id"))
                return False, None, error_msg
            
            # Parse and validate using fhir.resources
            resource_class = self.SUPPORTED_RESOURCE_TYPES[resource_type]
            parsed_resource = resource_class(**document)
            
            logger.info("FHIR resource validated successfully", 
                       resource_type=resource_type, 
                       document_id=document.get("_id"))
            
            return True, parsed_resource, None
            
        except ValidationError as e:
            error_msg = f"FHIR validation error: {str(e)}"
            logger.error("FHIR validation failed", 
                        error=error_msg, 
                        document_id=document.get("_id"),
                        validation_errors=e.errors())
            return False, None, error_msg
            
        except Exception as e:
            error_msg = f"Unexpected validation error: {str(e)}"
            logger.error("Unexpected validation error", 
                        error=error_msg, 
                        document_id=document.get("_id"))
            return False, None, error_msg
    
    def _is_fhir_document(self, document: Dict[str, Any]) -> bool:
        """Check if document has basic FHIR structure"""
        return (
            isinstance(document, dict) and
            "resourceType" in document and
            "id" in document
        )
    
    def get_validation_errors(self) -> List[Dict[str, Any]]:
        """Get list of validation errors"""
        return self.validation_errors.copy()
    
    def clear_validation_errors(self) -> None:
        """Clear validation errors"""
        self.validation_errors.clear()
    
    def is_supported_resource_type(self, resource_type: str) -> bool:
        """Check if resource type is supported"""
        return resource_type in self.SUPPORTED_RESOURCE_TYPES
