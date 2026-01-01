# Data Flow Documentation

## 1. Address Validation Flow

```
User App                    AAVA API                     Services                    Database
   │                           │                            │                           │
   │  POST /validate           │                            │                           │
   │  {address_data}           │                            │                           │
   │──────────────────────────▶│                            │                           │
   │                           │                            │                           │
   │                           │  1. Syntax Check           │                           │
   │                           │─────────────────────────────▶                          │
   │                           │  (pincode format, required) │                           │
   │                           │◀─────────────────────────────                          │
   │                           │                            │                           │
   │                           │  2. Pincode Validation     │                           │
   │                           │─────────────────────────────▶ Query pincode_db        │
   │                           │                            │──────────────────────────▶│
   │                           │                            │◀──────────────────────────│
   │                           │◀─────────────────────────────                          │
   │                           │                            │                           │
   │                           │  3. GIS Validation         │                           │
   │                           │─────────────────────────────▶ MapMyIndia API          │
   │                           │                            │  (if coords provided)     │
   │                           │◀─────────────────────────────                          │
   │                           │                            │                           │
   │                           │  4. DigiPin Generation     │                           │
   │                           │─────────────────────────────▶ DigiPin API              │
   │                           │◀─────────────────────────────                          │
   │                           │                            │                           │
   │                           │  5. Generate Address Hash (SHA256)                     │
   │                           │                            │                           │
   │                           │  6. Encrypt PII (AES-256-GCM)                          │
   │                           │                            │                           │
   │                           │  7. Store in DB            │                           │
   │                           │─────────────────────────────────────────────────────────▶
   │                           │◀─────────────────────────────────────────────────────────
   │                           │                            │                           │
   │                           │  8. Issue Verifiable Credential (VC-JWT)               │
   │                           │                            │                           │
   │  Response:                │                            │                           │
   │  {credential, digipin,    │                            │                           │
   │   address_hash, status}   │                            │                           │
   │◀──────────────────────────│                            │                           │
```

## 2. Consent Request Flow

```
Third Party                 AAVA API                     Database                    User
    │                           │                           │                          │
    │  POST /consent/request    │                           │                          │
    │  {address_hash, purpose}  │                           │                          │
    │──────────────────────────▶│                           │                          │
    │                           │                           │                          │
    │                           │  1. Verify address exists │                          │
    │                           │──────────────────────────▶│                          │
    │                           │◀──────────────────────────│                          │
    │                           │                           │                          │
    │                           │  2. Create pending consent│                          │
    │                           │──────────────────────────▶│                          │
    │                           │                           │                          │
    │                           │  3. Notify user (future)  │                          │
    │                           │───────────────────────────────────────────────────────▶
    │                           │                           │                          │
    │  Response:                │                           │                          │
    │  {consent_token, status}  │                           │                          │
    │◀──────────────────────────│                           │                          │
```

## 3. Address Fetch Flow

```
Third Party                 AAVA API                     Database
    │                           │                           │
    │  GET /address/fetch       │                           │
    │  Authorization: Bearer    │                           │
    │  {consent_token}          │                           │
    │──────────────────────────▶│                           │
    │                           │                           │
    │                           │  1. Validate consent token│
    │                           │──────────────────────────▶│
    │                           │◀──────────────────────────│
    │                           │                           │
    │                           │  2. Check token expiry    │
    │                           │  3. Check granted scopes  │
    │                           │                           │
    │                           │  4. Fetch encrypted record│
    │                           │──────────────────────────▶│
    │                           │◀──────────────────────────│
    │                           │                           │
    │                           │  5. Decrypt PII           │
    │                           │  6. Filter by scopes      │
    │                           │                           │
    │  Response:                │                           │
    │  {filtered_address_data}  │                           │
    │◀──────────────────────────│                           │
```

## Data Encryption Strategy

| Field | Storage | Encryption |
|-------|---------|------------|
| address_hash | Plain | SHA256 hash (irreversible) |
| recipient_name | Encrypted | AES-256-GCM |
| house_number | Encrypted | AES-256-GCM |
| street | Encrypted | AES-256-GCM |
| landmark | Encrypted | AES-256-GCM |
| locality | Plain | Needed for search |
| city | Plain | Needed for search |
| state | Plain | Needed for search |
| pincode | Plain | Needed for validation |
| coordinates | Encrypted | AES-256-GCM |
| digipin | Plain | Reference only |

