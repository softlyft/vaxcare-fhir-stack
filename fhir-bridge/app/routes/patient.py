"""
Patient API routes
"""
from typing import Dict, Any
import structlog
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from app.services.fhir_client import FHIRClient
from app.services.validator import FHIRValidator

logger = structlog.get_logger(__name__)
router = APIRouter()


class PatientResource(BaseModel):
    """Patient resource model"""
    resourceType: str = "Patient"
    id: str
    name: list
    gender: str
    birthDate: str


@router.post("/patient")
async def create_patient(patient: PatientResource):
    """
    Create a new patient resource and forward to FHIR server
    """
    try:
        # Convert to dict for processing
        patient_dict = patient.dict()
        
        logger.info("Creating patient", patient_id=patient_dict.get("id"))
        
        # Validate the patient resource
        validator = FHIRValidator()
        is_valid, parsed_resource, error_msg = validator.validate(patient_dict)
        
        if not is_valid:
            logger.warning("Patient validation failed", 
                          patient_id=patient_dict.get("id"),
                          error=error_msg)
            raise HTTPException(status_code=400, detail=f"Invalid patient resource: {error_msg}")
        
        # Post to FHIR server
        fhir_client = FHIRClient()
        success, fhir_error, response_data = await fhir_client.post_resource(patient_dict)
        
        if success:
            logger.info("Patient created successfully", 
                       patient_id=patient_dict.get("id"),
                       fhir_id=response_data.get("id") if response_data else None)
            return {
                "message": "Patient created successfully",
                "patient_id": patient_dict.get("id"),
                "fhir_id": response_data.get("id") if response_data else None,
                "resource": response_data
            }
        else:
            logger.error("Failed to create patient", 
                        patient_id=patient_dict.get("id"),
                        error=fhir_error)
            raise HTTPException(status_code=500, detail=f"Failed to create patient: {fhir_error}")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error creating patient", error=str(e))
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/patient/{patient_id}")
async def get_patient(patient_id: str):
    """
    Get a patient resource from FHIR server
    """
    try:
        logger.info("Getting patient", patient_id=patient_id)
        
        fhir_client = FHIRClient()
        success, patient_data = await fhir_client.get_resource("Patient", patient_id)
        
        if success and patient_data:
            logger.info("Patient retrieved successfully", patient_id=patient_id)
            return patient_data
        else:
            logger.warning("Patient not found", patient_id=patient_id)
            raise HTTPException(status_code=404, detail="Patient not found")
            
    except HTTPException:
        raise
    except Exception as e:
        logger.error("Unexpected error getting patient", error=str(e), patient_id=patient_id)
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")


@router.get("/patient")
async def search_patients(name: str = None, gender: str = None, birthdate: str = None):
    """
    Search for patients in FHIR server
    """
    try:
        logger.info("Searching patients", name=name, gender=gender, birthdate=birthdate)
        
        # Build search parameters
        params = {}
        if name:
            params["name"] = name
        if gender:
            params["gender"] = gender
        if birthdate:
            params["birthdate"] = birthdate
        
        fhir_client = FHIRClient()
        success, search_results = await fhir_client.search_resources("Patient", params)
        
        if success and search_results:
            logger.info("Patient search completed", 
                       result_count=len(search_results.get("entry", [])))
            return search_results
        else:
            logger.warning("No patients found", params=params)
            return {"resourceType": "Bundle", "type": "searchset", "entry": []}
            
    except Exception as e:
        logger.error("Unexpected error searching patients", error=str(e))
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")
