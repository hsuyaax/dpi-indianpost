# DHRUVA Address Validation System - Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           AAVA System Architecture                          │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐  │
│  │   Client    │───▶│ API Gateway │───▶│   OAuth2    │───▶│  Services   │  │
│  │  (App/Web)  │    │  (FastAPI)  │    │    Layer    │    │   Layer     │  │
│  └─────────────┘    └─────────────┘    └─────────────┘    └─────────────┘  │
│                                                                  │          │
│                     ┌────────────────────────────────────────────┼────────┐ │
│                     │              Service Layer                 ▼        │ │
│                     │  ┌───────────────────────────────────────────────┐  │ │
│                     │  │              Validation Engine               │  │ │
│                     │  │  ┌─────────┐ ┌─────────┐ ┌─────────────────┐  │  │ │
│                     │  │  │ Syntax  │ │   GIS   │ │    Pincode      │  │  │ │
│                     │  │  │ Checker │ │ Matcher │ │   Validator     │  │  │ │
│                     │  │  └─────────┘ └─────────┘ └─────────────────┘  │  │ │
│                     │  └───────────────────────────────────────────────┘  │ │
│                     │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐    │ │
│                     │  │   DigiPin   │ │  MapMyIndia │ │  Credential │    │ │
│                     │  │   Service   │ │   Client    │ │   Issuer    │    │ │
│                     │  └─────────────┘ └─────────────┘ └─────────────┘    │ │
│                     │  ┌─────────────┐ ┌─────────────┐                    │ │
│                     │  │   Consent   │ │ Encryption  │                    │ │
│                     │  │   Manager   │ │   Service   │                    │ │
│                     │  └─────────────┘ └─────────────┘                    │ │
│                     └─────────────────────────────────────────────────────┘ │
│                                           │                                 │
│                     ┌─────────────────────┼─────────────────────────────┐   │
│                     │     Data Layer      ▼                             │   │
│                     │  ┌───────────────────────────────────────────┐    │   │
│                     │  │              PostgreSQL                   │    │   │
│                     │  │  ┌─────────┐ ┌─────────┐ ┌─────────────┐  │    │   │
│                     │  │  │ Users   │ │Addresses│ │  Consents   │  │    │   │
│                     │  │  │ (OAuth) │ │(Encrypt)│ │  (Tokens)   │  │    │   │
│                     │  │  └─────────┘ └─────────┘ └─────────────┘  │    │   │
│                     │  │  ┌─────────┐ ┌─────────────────────────┐  │    │   │
│                     │  │  │Pincode  │ │    Credentials (VCs)    │  │    │   │
│                     │  │  │  DB     │ │                         │  │    │   │
│                     │  │  └─────────┘ └─────────────────────────┘  │    │   │
│                     │  └───────────────────────────────────────────┘    │   │
│                     └───────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                    External Services                                 │   │
│  │  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐              │   │
│  │  │   DigiPin   │    │ MapMyIndia  │    │ India Post  │              │   │
│  │  │     API     │    │   GIS API   │    │ Pincode DB  │              │   │
│  │  └─────────────┘    └─────────────┘    └─────────────┘              │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Component Details

### 1. API Gateway (FastAPI)
- REST API endpoints
- Request validation (Pydantic)
- Error handling with structured responses
- OpenAPI documentation

### 2. OAuth2 Layer
- JWT token issuance and validation
- Scope-based access control
- Refresh token support

### 3. Validation Engine
- **Syntax Checker**: Pincode format, required fields
- **GIS Matcher**: Coordinate-to-address consistency
- **Pincode Validator**: City/State/Pincode matching
- **Completeness Scorer**: Quality metrics

### 4. Service Layer
- **DigiPin Service**: Geocode encoding/decoding
- **MapMyIndia Client**: Geocoding, reverse geocoding
- **Credential Issuer**: W3C VC-JWT generation
- **Consent Manager**: Token-based access control
- **Encryption Service**: AES-256-GCM for PII

### 5. Data Layer (PostgreSQL)
- Encrypted PII fields
- Audit logging
- Transaction support

## Security Model

1. **Transport**: HTTPS only (TLS 1.3)
2. **Authentication**: OAuth2 + JWT
3. **Authorization**: Scope-based access
4. **Encryption at Rest**: AES-256-GCM for PII
5. **Hashing**: SHA256 for address deduplication
6. **Credentials**: Ed25519 signed VCs

