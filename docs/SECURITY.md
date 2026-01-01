# Security Documentation

## Threat Model

### Assets to Protect
1. **PII Data**: Names, exact addresses, phone numbers
2. **Credentials**: OAuth tokens, API keys, signing keys
3. **Verifiable Credentials**: Issued address proofs
4. **Consent Tokens**: Third-party access grants

### Threat Actors
1. **External Attackers**: Attempting data theft
2. **Malicious Third Parties**: Exceeding consent scope
3. **Insider Threats**: Unauthorized data access
4. **State-Level Actors**: Mass surveillance attempts

---

## Security Controls

### 1. Authentication & Authorization

| Control | Implementation |
|---------|----------------|
| API Authentication | OAuth2 with JWT |
| Token Expiry | Access: 1 hour, Refresh: 7 days |
| Scope Enforcement | Per-endpoint validation |
| Rate Limiting | 100 req/min per client |

### 2. Encryption

| Layer | Algorithm | Key Management |
|-------|-----------|----------------|
| Transport | TLS 1.3 | Certificate-based |
| PII at Rest | AES-256-GCM | Env variable |
| Address Hash | SHA256 | N/A (one-way) |
| VC Signatures | Ed25519 | Env variable |

### 3. Key Management

```
Environment Variables (NEVER committed):
├── DATABASE_URL          # PostgreSQL connection string
├── ENCRYPTION_KEY        # 32-byte AES key (base64)
├── VC_SIGNING_KEY        # Ed25519 private key (base64)
├── JWT_SECRET_KEY        # JWT signing secret
├── MAPMYINDIA_API_KEY    # GIS API key
└── DIGIPIN_API_KEY       # DigiPin API key (if required)
```

### 4. Input Validation

- All inputs validated via Pydantic schemas
- Pincode: 6 digits, first digit 1-8
- Coordinates: Valid lat/long ranges
- SQL injection: Parameterized queries (SQLAlchemy ORM)
- XSS: JSON-only responses

### 5. Audit Logging

| Event | Logged Data |
|-------|-------------|
| Address validation | user_id, timestamp, result |
| Consent grant | requestor, scope, timestamp |
| Data access | token, fields accessed, timestamp |
| Auth failures | IP, timestamp, reason |

---

## Compliance Considerations

### DEPA (Data Empowerment and Protection Architecture)
- ✅ Explicit consent before data sharing
- ✅ Purpose limitation (scope-based access)
- ✅ Data minimization (hash-based identification)
- ✅ User control (revocable consent tokens)

### Privacy by Design
- ✅ PII encrypted at rest
- ✅ Address hash for identification (not raw address)
- ✅ Third parties receive only requested fields
- ✅ Consent tokens with expiry

---

## Incident Response

1. **Detection**: Monitor audit logs for anomalies
2. **Containment**: Revoke compromised tokens/keys
3. **Recovery**: Rotate encryption keys, re-encrypt data
4. **Reporting**: Notify affected users within 72 hours

