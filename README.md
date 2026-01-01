# DHRUVA Address Validation System

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.128-green.svg)](https://fastapi.tiangolo.com/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A production-grade **Aadhaar-Aligned Verifiable Address (AAVA)** system for India, implementing DEPA-compliant consent management, W3C Verifiable Credentials, and multi-factor address validation.

## 🌟 Features

- **🔐 OAuth2 Authentication** - JWT-based authentication with access/refresh tokens
- **📍 Multi-Factor Address Validation** - Syntax, pincode, GIS, and completeness checks
- **🏆 W3C Verifiable Credentials** - Ed25519-signed VCs for validated addresses
- **🔒 AES-256-GCM Encryption** - PII encryption at rest
- **📌 DigiPin Integration** - 10-character geocode encoding/decoding
- **✅ DEPA-Compliant Consent** - Granular consent management
- **🗄️ PostgreSQL Backend** - Production-ready data persistence

## 📋 Prerequisites

- Python 3.10+
- PostgreSQL 14+
- Git

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/dhruva-address-validation.git
cd dhruva-address-validation
```

### 2. Create Virtual Environment

```bash
python -m venv .venv

# Windows
.venv\Scripts\activate

# Linux/Mac
source .venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure Environment

```bash
# Copy the example environment file
cp .env.example .env

# Edit .env with your settings
# - DATABASE_URL: Your PostgreSQL connection string
# - ENCRYPTION_KEY: Generate with: python -c "import secrets,base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"
# - JWT_SECRET_KEY: Generate with: python -c "import secrets; print(secrets.token_urlsafe(32))"
# - VC_SIGNING_KEY: Generate with scripts/generate_keys.py
```

### 5. Setup Database

```bash
# Create database
psql -U postgres -c "CREATE DATABASE dhruva_db;"

# Run migrations
alembic upgrade head
```

### 6. Run the Application

```bash
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 7. Access API Documentation

- **Swagger UI**: http://127.0.0.1:8000/docs
- **ReDoc**: http://127.0.0.1:8000/redoc

## 🧪 Run Demo

```bash
python demo_tests.py
```

This demonstrates:
1. User registration & OAuth2 authentication
2. Address validation with VC issuance
3. DigiPin geocoding operations

## 📁 Project Structure

```
dhruva-address-validation/
├── app/
│   ├── main.py              # FastAPI application & routes
│   ├── config.py            # Environment configuration
│   ├── database.py          # PostgreSQL connection
│   ├── db_models.py         # SQLAlchemy ORM models
│   ├── schemas.py           # Pydantic request/response models
│   ├── auth.py              # OAuth2 + JWT authentication
│   ├── encryption.py        # AES-256-GCM encryption service
│   └── services/
│       ├── validation.py    # Multi-factor validation engine
│       ├── credentials.py   # W3C VC-JWT issuance
│       ├── consent.py       # DEPA consent management
│       ├── digipin.py       # DigiPin geocoding
│       ├── pincode.py       # Pincode validation
│       └── mapmyindia.py    # MapMyIndia GIS integration
├── alembic/                 # Database migrations
├── tests/                   # Test suite
├── docs/                    # Documentation
│   ├── ARCHITECTURE.md      # System architecture
│   ├── DATA_FLOW.md         # Data flow diagrams
│   ├── SECURITY.md          # Security considerations
│   └── DECISIONS.md         # Architecture decisions
├── scripts/                 # Utility scripts
├── .env.example             # Environment template
├── requirements.txt         # Python dependencies
├── demo_tests.py            # Demo script
└── README.md
```

## 🔌 API Endpoints

### Authentication
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register` | Register new user |
| POST | `/auth/token` | OAuth2 login |
| POST | `/auth/refresh` | Refresh access token |

### Address Validation
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/validate` | Validate address (authenticated) |
| POST | `/validate/basic` | Basic validation (no auth) |
| GET | `/address/{hash}` | Get address status |

### DigiPin
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/digipin/lookup` | Generate DigiPin from coordinates |
| POST | `/digipin/decode` | Decode DigiPin to coordinates |

### Consent
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/consent/request` | Request consent |
| GET | `/address/fetch` | Fetch address with consent token |

### Credentials
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/credentials/verify` | Verify VC-JWT |
| GET | `/credentials/jwk` | Get public key (JWK) |

## 🔐 Security

- **Encryption**: AES-256-GCM for PII at rest
- **Authentication**: OAuth2 with JWT tokens
- **Signing**: Ed25519 for Verifiable Credentials
- **Hashing**: SHA-256 for address fingerprints, bcrypt for passwords

See [docs/SECURITY.md](docs/SECURITY.md) for detailed security documentation.

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=app tests/

# Run specific test file
pytest tests/test_validation.py -v
```

## 📜 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🙏 Acknowledgments

- [UIDAI AAVA Framework](https://uidai.gov.in/) - Address validation standards
- [DEPA](https://depa.world/) - Consent management framework
- [W3C Verifiable Credentials](https://www.w3.org/TR/vc-data-model/) - VC specifications
- [India Post DigiPin](https://www.indiapost.gov.in/) - Geocoding system

## 📞 Support

For questions or issues, please open a GitHub issue.

---

**Built for Digital India 🇮🇳**
