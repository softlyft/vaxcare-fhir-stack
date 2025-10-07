# FHIR Stack for VaxCare Africa

A complete offline-first vaccination data platform that manages clinical data ingestion, validation, and synchronization between CouchDB (JSON store) and a FHIR Server (canonical store).

## Architecture

The FHIR Stack consists of three main components:

1. **CouchDB** - FHIR JSON storage and sync for field devices
2. **HAPI FHIR Server** - FHIR-compliant canonical data store  
3. **FHIR Bridge** - FastAPI service for validation, sync, and forwarding

## Features

✅ **Real-time Sync**: Listens to CouchDB's `_changes` feed continuously  
✅ **FHIR Validation**: Validates FHIR resources using `fhir.resources` (R4)  
✅ **Automatic Forwarding**: Forwards valid documents to HAPI FHIR Server  
✅ **Checkpoint Management**: Maintains sync state for restart resilience  
✅ **Manual Sync**: Provides `/sync` endpoint for forced synchronization  
✅ **Health Monitoring**: Exposes `/health` endpoint for service status  
✅ **Resource Support**: Handles Patient and Immunization resources  

## Quick Start

### Prerequisites

- Docker and Docker Compose
- Python 3.12+ (for local development)

### Running the Stack

1. **Clone and navigate to the project:**
   ```bash
   cd fhir-bridge
   ```

2. **Start all services:**
   ```bash
   docker-compose -f docker-compose.fhir.yml up -d
   ```

3. **Check service health:**
   ```bash
   curl http://localhost:8000/health
   ```

4. **View logs:**
   ```bash
   docker-compose -f docker-compose.fhir.yml logs -f fhir-bridge
   ```

### Service URLs

- **FHIR Bridge API**: http://localhost:8000
- **CouchDB**: http://localhost:5984
- **HAPI FHIR Server**: http://localhost:8080/fhir

## API Endpoints

### Core Endpoints

- `GET /` - API information
- `GET /health` - Health check for all services
- `POST /sync` - Manual sync all CouchDB documents

### Patient Endpoints

- `POST /api/v1/patient` - Create a new patient
- `GET /api/v1/patient/{id}` - Get patient by ID
- `GET /api/v1/patient` - Search patients (supports name, gender, birthdate filters)

### Immunization Endpoints

- `POST /api/v1/immunization` - Create a new immunization
- `GET /api/v1/immunization/{id}` - Get immunization by ID
- `GET /api/v1/immunization` - Search immunizations
- `GET /api/v1/immunization/patient/{patient_id}` - Get all immunizations for a patient

## Configuration

### Environment Variables

```bash
COUCHDB_URL=http://admin:secret@couchdb:5984
COUCHDB_DB=fhir_records
FHIR_SERVER_URL=http://fhir-server:8080/fhir
LOG_LEVEL=info
CHECKPOINT_FILE=/app/checkpoints/last_seq.txt
```

### CouchDB Setup

The CouchDB database `fhir_records` will be created automatically. Documents should follow FHIR R4 format:

```json
{
  "_id": "patient-123",
  "resourceType": "Patient",
  "id": "patient-123",
  "name": [{"family": "Doe", "given": ["John"]}],
  "gender": "male",
  "birthDate": "1990-01-01"
}
```

## Development

### Local Development

1. **Install dependencies:**
   ```bash
   cd fhir-bridge
   pip install -r requirements.txt
   ```

2. **Set environment variables:**
   ```bash
   cp env.example .env
   # Edit .env with your configuration
   ```

3. **Run the application:**
   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

### Project Structure

```
fhir-bridge/
├── app/
│   ├── main.py                 # FastAPI application
│   ├── routes/
│   │   ├── patient.py         # Patient API routes
│   │   └── immunization.py    # Immunization API routes
│   ├── services/
│   │   ├── couchdb_listener.py # CouchDB changes listener
│   │   ├── fhir_client.py     # HAPI FHIR Server client
│   │   └── validator.py       # FHIR resource validator
│   └── utils/
│       └── logger.py          # Structured logging
├── Dockerfile
├── requirements.txt
└── env.example
```

## How It Works

### Continuous Sync Process

1. **CouchDB Listener** connects to CouchDB's `_changes` feed using long-polling
2. **Document Processing**: When new documents arrive:
   - Fetch document from CouchDB
   - Validate against FHIR R4 schema using `fhir.resources`
   - Forward valid documents to HAPI FHIR Server
3. **Checkpoint Management**: Saves last processed sequence number for restart resilience
4. **Error Handling**: Invalid documents are logged but not forwarded

### Manual Sync

The `/sync` endpoint allows manual synchronization of all CouchDB documents:

```bash
curl -X POST http://localhost:8000/sync
```

### Health Monitoring

The `/health` endpoint provides comprehensive status:

```json
{
  "status": "healthy",
  "services": {
    "couchdb": "connected",
    "fhir_server": "connected"
  },
  "listener": {
    "running": true,
    "last_seq": "123-g1a2b3c4d5e6f7g8h9i0j1k2l3m4n5o6p7q8r9s0t1u2v3w4x5y6z7"
  }
}
```

## Testing

### Test Patient Creation

```bash
curl -X POST http://localhost:8000/api/v1/patient \
  -H "Content-Type: application/json" \
  -d '{
    "resourceType": "Patient",
    "id": "test-patient-1",
    "name": [{"family": "Smith", "given": ["Jane"]}],
    "gender": "female",
    "birthDate": "1985-05-15"
  }'
```

### Test Immunization Creation

```bash
curl -X POST http://localhost:8000/api/v1/immunization \
  -H "Content-Type: application/json" \
  -d '{
    "resourceType": "Immunization",
    "id": "test-immunization-1",
    "status": "completed",
    "vaccineCode": {
      "coding": [{
        "system": "http://hl7.org/fhir/sid/cvx",
        "code": "01",
        "display": "DTP"
      }]
    },
    "patient": {"reference": "Patient/test-patient-1"},
    "occurrenceDateTime": "2024-01-15T10:30:00Z"
  }'
```

## Troubleshooting

### Common Issues

1. **Services not starting**: Check Docker logs with `docker-compose logs`
2. **Sync not working**: Verify CouchDB and FHIR Server connectivity via `/health`
3. **Validation errors**: Check document format against FHIR R4 specification
4. **Checkpoint issues**: Delete checkpoint file to restart from beginning

### Logs

View structured logs:
```bash
docker-compose -f docker-compose.fhir.yml logs -f fhir-bridge
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.
