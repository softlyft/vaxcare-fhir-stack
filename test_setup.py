#!/usr/bin/env python3
"""
Test script to verify FHIR Stack setup
"""
import requests
import json
import time

def test_fhir_bridge():
    """Test FHIR Bridge endpoints"""
    base_url = "http://localhost:8000"
    
    print("Testing FHIR Bridge Setup...")
    print("=" * 50)
    
    # Test root endpoint
    try:
        response = requests.get(f"{base_url}/")
        print(f"✅ Root endpoint: {response.status_code}")
        print(f"   Response: {response.json()}")
    except Exception as e:
        print(f"❌ Root endpoint failed: {e}")
    
    # Test health endpoint
    try:
        response = requests.get(f"{base_url}/health")
        print(f"✅ Health endpoint: {response.status_code}")
        health_data = response.json()
        print(f"   Status: {health_data.get('status')}")
        print(f"   Services: {health_data.get('services')}")
    except Exception as e:
        print(f"❌ Health endpoint failed: {e}")
    
    # Test patient creation
    try:
        patient_data = {
            "resourceType": "Patient",
            "id": "test-patient-001",
            "name": [{"family": "Test", "given": ["User"]}],
            "gender": "male",
            "birthDate": "1990-01-01"
        }
        
        response = requests.post(
            f"{base_url}/api/v1/patient",
            json=patient_data,
            headers={"Content-Type": "application/json"}
        )
        print(f"✅ Patient creation: {response.status_code}")
        if response.status_code == 200:
            print(f"   Created patient: {response.json()}")
    except Exception as e:
        print(f"❌ Patient creation failed: {e}")
    
    # Test immunization creation
    try:
        immunization_data = {
            "resourceType": "Immunization",
            "id": "test-immunization-001",
            "status": "completed",
            "vaccineCode": {
                "coding": [{
                    "system": "http://hl7.org/fhir/sid/cvx",
                    "code": "01",
                    "display": "DTP"
                }]
            },
            "patient": {"reference": "Patient/test-patient-001"},
            "occurrenceDateTime": "2024-01-15T10:30:00Z"
        }
        
        response = requests.post(
            f"{base_url}/api/v1/immunization",
            json=immunization_data,
            headers={"Content-Type": "application/json"}
        )
        print(f"✅ Immunization creation: {response.status_code}")
        if response.status_code == 200:
            print(f"   Created immunization: {response.json()}")
    except Exception as e:
        print(f"❌ Immunization creation failed: {e}")
    
    print("\n" + "=" * 50)
    print("Test completed!")

if __name__ == "__main__":
    print("Waiting for services to start...")
    time.sleep(10)  # Wait for services to start
    test_fhir_bridge()
