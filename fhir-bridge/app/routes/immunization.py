"""
Immunization API routes
"""
from typing import Dict, Any, List, Optional
import structlog
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services.fhir_client import FHIRClient
from app.services.validator import FHIRValidator

logger = structlog.get_logger(__name__)
router = APIRouter()


class ImmunizationResource(BaseModel):
    """Immunization resource model"""
    resourceType: str = "Immunization"
    id: str
    status: str
    vaccineCode: dict
    patient: dict
    occurrenceDateTime: str
    lotNumber: Optional[str] = None
    expirationDate: Optional[str] = None


@router.post("/immunization")
async def create_immunization(immunization: ImmunizationResource):
    """
    Create a new immunization resource and forward to FHIR server
    """
    try:
        # Convert to dict for processing
        immunization_dict = immunization.dict()
        
        logger.info("Creating immunization", immunization_id=immunization_dict.get("id"))
        
        # Validate the immunization resource
        validator = FHIRValidator()
        is_valid, parsed_resource, error_msg = validator.validate(immunization_dict)
        
        if not is_valid:
            logger.warning("Immunization validation failed", 
                          immunization_id=immunization_dict.get("id"),
                          error=error_msg)
            raise HTTPException(status_code=400, detail=f"Invalid immunization resource: {error_msg}")
        
        # Post to FHIR server
        fhir_client = FHIRClient()
        success, fhir_error, response_data = await fhir_client.post_resource(immunization_dict)
        
        if success:
            logger.info("Immunization created successfully", 
                       immunization_id=immunization_dict.get("id"),
                       fhir_id=response_data.get("id") if response_data else None)
            return {
                "message": "Immunization created successfully",
                "immunization_id": immunization_dict.get("id"),
                "fhir_id": response_data.get("id") if response_data else None,
                "resource": response_data
            }
        else:
            logger.error("Failed to create immunization", 
                        immunization_id=immunization_dict.get("id"),
                        error=fhir_error)
            raise HTTPException(status_code=500, detail=f"Failed to create immunization: {fhir_error}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error creating immunization", error=str(e))
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/immunization/{immunization_id}")
async def get_immunization(immunization_id: str):
    """
    Get an immunization resource from FHIR server
    """
    try:
        logger.info("Getting immunization", immunization_id=immunization_id)
        
        fhir_client = FHIRClient()
        success, immunization_data = await fhir_client.get_resource("Immunization", immunization_id)
        
        if success and immunization_data:
            logger.info("Immunization retrieved successfully", immunization_id=immunization_id)
            return immunization_data
        else:
            logger.warning("Immunization not found", immunization_id=immunization_id)
            raise HTTPException(status_code=404, detail="Immunization not found")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error getting immunization", error=str(e), immunization_id=immunization_id)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/immunization")
async def search_immunizations(
    patient_id: str = None, 
    vaccine_code: str = None, 
    status: str = None,
    date_from: str = None,
    date_to: str = None
):
    """
    Search for immunizations in FHIR server
    """
    try:
        logger.info("Searching immunizations", 
                   patient_id=patient_id, 
                   vaccine_code=vaccine_code, 
                   status=status,
                   date_from=date_from,
                   date_to=date_to)
        
        # Build search parameters
        params = {}
        if patient_id:
            params["patient"] = patient_id
        if vaccine_code:
            params["vaccine-code"] = vaccine_code
        if status:
            params["status"] = status
        if date_from:
            params["date"] = f"ge{date_from}"
        if date_to:
            if "date" in params:
                params["date"] = f"{params['date']}&le{date_to}"
            else:
                params["date"] = f"le{date_to}"
        
        fhir_client = FHIRClient()
        success, search_results = await fhir_client.search_resources("Immunization", params)
        
        if success and search_results:
            logger.info("Immunization search completed", 
                       result_count=len(search_results.get("entry", [])))
            return search_results
        else:
            logger.warning("No immunizations found", params=params)
            return {"resourceType": "Bundle", "type": "searchset", "entry": []}
            
    except Exception as e:
        logger.error("Unexpected error searching immunizations", error=str(e))
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/immunization/patient/{patient_id}")
async def get_patient_immunizations(patient_id: str):
    """
    Get all immunizations for a specific patient
    """
    try:
        logger.info("Getting immunizations for patient", patient_id=patient_id)
        
        fhir_client = FHIRClient()
        success, search_results = await fhir_client.search_resources("Immunization", {"patient": patient_id})
        
        if success and search_results:
            immunizations = []
            for entry in search_results.get("entry", []):
                if "resource" in entry:
                    immunizations.append(entry["resource"])
            
            logger.info("Patient immunizations retrieved", 
                       patient_id=patient_id,
                       count=len(immunizations))
            return {
                "patient_id": patient_id,
                "immunizations": immunizations,
                "count": len(immunizations)
            }
        else:
            logger.warning("No immunizations found for patient", patient_id=patient_id)
            return {
                "patient_id": patient_id,
                "immunizations": [],
                "count": 0
            }
            
    except Exception as e:
        logger.error("Unexpected error getting patient immunizations", 
                    error=str(e), 
                    patient_id=patient_id)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")
