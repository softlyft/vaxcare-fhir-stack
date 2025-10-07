#!/bin/bash

# FHIR Stack Startup Script for VaxCare Africa

echo "🚀 Starting FHIR Stack for VaxCare Africa..."
echo "=============================================="

# Check if Docker is running
if ! docker info > /dev/null 2>&1; then
    echo "❌ Docker is not running. Please start Docker first."
    exit 1
fi

# Check if docker-compose is available
if ! command -v docker-compose &> /dev/null; then
    echo "❌ docker-compose is not installed. Please install docker-compose first."
    exit 1
fi

echo "✅ Docker and docker-compose are available"

# Start the services
echo "📦 Starting services with Docker Compose..."
docker-compose -f docker-compose.fhir.yml up -d

# Wait for services to be ready
echo "⏳ Waiting for services to start..."
sleep 30

# Check service health
echo "🔍 Checking service health..."

# Check CouchDB
echo -n "CouchDB: "
if curl -s http://localhost:5984/ > /dev/null; then
    echo "✅ Running"
else
    echo "❌ Not responding"
fi

# Check FHIR Server
echo -n "FHIR Server: "
if curl -s http://localhost:8080/fhir/metadata > /dev/null; then
    echo "✅ Running"
else
    echo "❌ Not responding"
fi

# Check FHIR Bridge
echo -n "FHIR Bridge: "
if curl -s http://localhost:8000/health > /dev/null; then
    echo "✅ Running"
else
    echo "❌ Not responding"
fi

echo ""
echo "🎉 FHIR Stack is ready!"
echo ""
echo "Service URLs:"
echo "  FHIR Bridge API: http://localhost:8000"
echo "  CouchDB:         http://localhost:5984"
echo "  HAPI FHIR:       http://localhost:8080/fhir"
echo ""
echo "API Documentation: http://localhost:8000/docs"
echo ""
echo "To view logs: docker-compose -f docker-compose.fhir.yml logs -f"
echo "To stop: docker-compose -f docker-compose.fhir.yml down"
echo ""
echo "Run test: python test_setup.py"
