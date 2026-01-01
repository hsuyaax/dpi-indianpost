# Technical Decisions Log

## Date: January 1, 2026

---

## Decision 1: Database Selection
**Choice**: PostgreSQL
**Rationale**: Production-grade, supports field-level encryption, excellent for concurrent access, robust transaction support.
**Alternatives Considered**: SQLite (rejected - not suitable for production multi-user scenarios)

---

## Decision 2: Cryptographic Strategy

### 2a. Address Hashing
**Choice**: SHA256
**Rationale**: Industry standard, sufficient for address deduplication and privacy-preserving ID generation.

### 2b. Field-Level Encryption (PII)
**Choice**: AES-256-GCM
**Rationale**: Authenticated encryption providing both confidentiality and integrity. GCM mode prevents tampering.
**Key Storage**: Environment variable (ENCRYPTION_KEY)

### 2c. Verifiable Credential Signing
**Choice**: Ed25519 (via environment variable for private key)
**Rationale**: Fast, secure, compact signatures. Modern standard for VCs.
**Key Storage**: Environment variable (VC_SIGNING_KEY)

---

## Decision 3: External Integrations

### 3a. DigiPin
**Choice**: Official DigiPin API
**Status**: Will integrate with official API endpoints

### 3b. Pincode Database
**Choice**: Static database from data.gov.in
**Rationale**: Reliable, doesn't require external API calls, can be updated periodically

### 3c. GIS Provider
**Choice**: MapMyIndia
**API Key**: Stored in environment variable (MAPMYINDIA_API_KEY)
**Features Used**: Geocoding, reverse geocoding, coordinate validation

### 3d. DigiLocker
**Choice**: Not in scope for current phase

---

## Decision 4: Authentication
**Choice**: OAuth2 with JWT tokens
**Rationale**: Industry standard, supports third-party integrations, stateless authentication

---

## Decision 5: Deployment
**Choice**: Local development (Docker-ready)
**Future**: Can be containerized for cloud deployment

---

## Decision 6: Timezone
**Choice**: All timestamps in IST (Asia/Kolkata)
**Implementation**: pytz with timezone-aware datetime objects

