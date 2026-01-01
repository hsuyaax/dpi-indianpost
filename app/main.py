"""
DHRUVA Address Validation System - Main Application

FastAPI application with all routes.
"""

from fastapi import FastAPI, HTTPException, Depends, status, Query, Request
from fastapi.security import OAuth2PasswordRequestForm
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from datetime import datetime
from typing import Optional
from pydantic import BaseModel
import pytz
import logging
import uuid

from app.config import get_settings
from app.database import get_db, engine, Base
from app.db_models import Address, User, VerifiableCredential as VCModel, VerificationMethod
from app.schemas import (
    AddressInput, 
    DhruvaCredentialResponse, 
    ConsentRequest, 
    ConsentToken,
    UserCreate,
    Token,
    APIResponse,
    ErrorResponse,
    AddressResponse,
    DigiPinRequest,
    DigiPinResponse,
    DigiPinDecodeResponse
)
from app.auth import (
    get_auth_service, 
    get_current_user, 
    get_current_active_user,
    AuthenticationError
)
from app.encryption import get_encryption_service
from app.services.validation import get_validation_engine
from app.services.credentials import get_credential_service, CredentialServiceError
from app.services.consent import get_consent_service, ConsentServiceError
from app.services.digipin import get_digipin_service, DigiPinServiceError

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

IST = pytz.timezone('Asia/Kolkata')

# Create FastAPI app
app = FastAPI(
    title="DHRUVA Address Validation System (AAVA)",
    description="""
    Privacy-preserving address validation API aligned with DHRUVA principles.
    
    ## Features
    - **Address Validation**: Multi-factor verification (syntax, pincode, GIS)
    - **Verifiable Credentials**: W3C-compliant VC-JWT issuance
    - **DigiPin Integration**: 10-character geocode support
    - **Consent Management**: DEPA-aligned third-party access
    - **OAuth2 Authentication**: Secure API access
    
    ## Privacy
    - PII encrypted at rest (AES-256-GCM)
    - Address hash for identification (SHA256)
    - Scope-based data access
    """,
    version="2.0.0",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================================================
# Exception Handlers
# ============================================================================

@app.exception_handler(AuthenticationError)
async def auth_exception_handler(request: Request, exc: AuthenticationError):
    return JSONResponse(
        status_code=status.HTTP_401_UNAUTHORIZED,
        content={
            "success": False,
            "error_code": "AUTH_ERROR",
            "message": str(exc),
            "timestamp": datetime.now(IST).isoformat()
        }
    )


@app.exception_handler(ConsentServiceError)
async def consent_exception_handler(request: Request, exc: ConsentServiceError):
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "success": False,
            "error_code": "CONSENT_ERROR",
            "message": str(exc),
            "timestamp": datetime.now(IST).isoformat()
        }
    )


@app.exception_handler(CredentialServiceError)
async def credential_exception_handler(request: Request, exc: CredentialServiceError):
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "error_code": "CREDENTIAL_ERROR",
            "message": str(exc),
            "timestamp": datetime.now(IST).isoformat()
        }
    )


# ============================================================================
# Health & Info
# ============================================================================

@app.get("/", tags=["Health"])
async def root():
    """API root - health check."""
    return {
        "service": "DHRUVA Address Validation System",
        "version": "2.0.0",
        "status": "operational",
        "timestamp": datetime.now(IST).isoformat()
    }


@app.get("/health", tags=["Health"])
async def health_check(db: Session = Depends(get_db)):
    """Detailed health check including database."""
    from sqlalchemy import text
    try:
        # Test database connection
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {e}"
    
    return {
        "status": "healthy" if db_status == "connected" else "degraded",
        "database": db_status,
        "timestamp": datetime.now(IST).isoformat()
    }


# ============================================================================
# Authentication
# ============================================================================

@app.post("/auth/register", response_model=APIResponse, tags=["Authentication"])
async def register_user(
    user_data: UserCreate,
    db: Session = Depends(get_db)
):
    """Register a new user account."""
    try:
        auth_service = get_auth_service()
        user = auth_service.create_user(db, user_data)
        
        return APIResponse(
            success=True,
            message="User registered successfully",
            data={"user_id": str(user.id), "email": user.email},
            timestamp=datetime.now(IST)
        )
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    except Exception as e:
        logger.error(f"Registration error: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Registration failed: {str(e)}"
        )


@app.post("/auth/token", response_model=Token, tags=["Authentication"])
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db)
):
    """OAuth2 login - get access token."""
    auth_service = get_auth_service()
    user = auth_service.authenticate_user(
        db, 
        form_data.username, 
        form_data.password
    )
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    return auth_service.create_tokens(str(user.id), form_data.scopes)


@app.post("/auth/refresh", response_model=Token, tags=["Authentication"])
async def refresh_token(refresh_token: str):
    """Get new access token using refresh token."""
    auth_service = get_auth_service()
    try:
        return auth_service.refresh_access_token(refresh_token)
    except AuthenticationError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )


# ============================================================================
# Address Validation
# ============================================================================

@app.post("/validate", response_model=DhruvaCredentialResponse, tags=["Address Validation"])
async def validate_address(
    address: AddressInput,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """
    Validate an address and receive a Verifiable Credential.
    
    **Process:**
    1. Syntax validation
    2. Pincode-location consistency check
    3. GIS validation (if coordinates provided)
    4. DigiPin generation (if coordinates provided)
    5. Issue signed Verifiable Credential
    """
    # Get services
    validator = get_validation_engine(db)
    encryption = get_encryption_service()
    credential_service = get_credential_service()
    
    # Validate address
    verification_status, digipin = await validator.validate(address)
    
    # Generate address hash
    address_hash = validator.generate_address_hash(address)
    
    # Check if address already exists
    existing = db.query(Address).filter(
        Address.address_hash == address_hash
    ).first()
    
    if existing:
        # Return existing credential
        vc = db.query(VCModel).filter(
            VCModel.address_id == existing.id
        ).order_by(VCModel.issued_at.desc()).first()
        
        if vc:
            return DhruvaCredentialResponse(
                credential_id=vc.credential_id,
                address_hash=address_hash,
                digipin=existing.digipin,
                user_did=vc.subject_did,
                valid_from=vc.valid_from,
                valid_until=vc.valid_until,
                issuer=vc.issuer_did,
                status=verification_status,
                vc_jwt=vc.vc_jwt
            )
    
    # Store address with encrypted PII
    db_address = Address(
        user_id=current_user.id,
        address_hash=address_hash,
        recipient_name_encrypted=encryption.encrypt(address.recipient_name),
        house_number_encrypted=encryption.encrypt(address.house_number),
        street_encrypted=encryption.encrypt(address.street),
        landmark_encrypted=encryption.encrypt_optional(address.landmark),
        locality=address.locality,
        city=address.city,
        state=address.state,
        pincode=address.pincode,
        country=address.country,
        digipin=digipin,
        is_verified=verification_status.is_verified,
        verification_method=VerificationMethod(verification_status.verification_method.value),
        confidence_score=verification_status.confidence_score,
        completeness_score=verification_status.completeness_score,
        verified_at=verification_status.verified_at,
        verifier_id=verification_status.verifier_id
    )
    
    # Add coordinates if provided
    if address.coordinates:
        db_address.latitude_encrypted = encryption.encrypt(
            str(address.coordinates.latitude)
        )
        db_address.longitude_encrypted = encryption.encrypt(
            str(address.coordinates.longitude)
        )
    
    db.add(db_address)
    db.commit()
    db.refresh(db_address)
    
    # Issue Verifiable Credential
    user_did = f"did:dhruva:user:{current_user.id}"
    
    credential = credential_service.issue_credential(
        user_did=user_did,
        address_hash=address_hash,
        locality=address.locality,
        city=address.city,
        state=address.state,
        pincode=address.pincode,
        country=address.country,
        verification_status=verification_status,
        digipin=digipin
    )
    
    # Store credential in database
    vc_record = VCModel(
        credential_id=credential.credential_id,
        address_id=db_address.id,
        issuer_did=credential.issuer,
        subject_did=user_did,
        credential_type=["VerifiableCredential", "AddressCredential"],
        vc_jwt=credential.vc_jwt,
        valid_from=credential.valid_from,
        valid_until=credential.valid_until
    )
    
    db.add(vc_record)
    db.commit()
    
    logger.info(f"Address validated: {address_hash[:16]}... for user {current_user.id}")
    
    return credential


# ============================================================================
# Basic Validation (No Auth Required)
# ============================================================================

class BasicAddressInput(BaseModel):
    """Simplified address input for basic validation."""
    address_line1: str
    address_line2: Optional[str] = None
    city: str
    state: str
    pincode: str
    country: str = "India"
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class BasicValidationResponse(BaseModel):
    """Basic validation result without credential issuance."""
    is_valid: bool
    validation_score: float
    validation_factors: dict
    normalized_address: Optional[dict] = None


@app.post("/validate/basic", response_model=BasicValidationResponse, tags=["Address Validation"])
async def validate_address_basic(address: BasicAddressInput):
    """
    Basic address validation without authentication.
    Does not issue credentials or store data.
    """
    import re
    
    # Simple syntax validation
    errors = []
    
    # Check pincode format (6 digits, first digit 1-8)
    pincode_valid = bool(re.match(r'^[1-8]\d{5}$', address.pincode))
    if not pincode_valid:
        errors.append("Invalid pincode format")
    
    # Check required fields have content
    syntax_valid = all([
        address.address_line1 and len(address.address_line1.strip()) >= 3,
        address.city and len(address.city.strip()) >= 2,
        address.state and len(address.state.strip()) >= 2,
        address.pincode and len(address.pincode) == 6
    ])
    
    if not syntax_valid:
        errors.append("Missing or invalid required fields")
    
    # Calculate completeness
    fields_filled = sum([
        1 if address.address_line1 else 0,
        1 if address.address_line2 else 0,
        1 if address.city else 0,
        1 if address.state else 0,
        1 if address.pincode else 0,
        1 if address.latitude else 0,
        1 if address.longitude else 0,
    ])
    completeness_score = fields_filled / 7.0
    
    # GIS validation (simplified - just check if coordinates are in India range)
    gis_valid = None
    if address.latitude and address.longitude:
        gis_valid = (6.0 <= address.latitude <= 38.0) and (68.0 <= address.longitude <= 98.0)
    
    # Overall score
    score = 0.0
    if syntax_valid:
        score += 0.3
    if pincode_valid:
        score += 0.3
    if gis_valid:
        score += 0.2
    score += completeness_score * 0.2
    
    is_valid = syntax_valid and pincode_valid and score >= 0.5
    
    return BasicValidationResponse(
        is_valid=is_valid,
        validation_score=round(score, 2),
        validation_factors={
            "syntax_valid": syntax_valid,
            "pincode_valid": pincode_valid,
            "gis_valid": gis_valid,
            "completeness_score": round(completeness_score, 2)
        },
        normalized_address={
            "address_line1": address.address_line1.strip(),
            "city": address.city.strip(),
            "state": address.state.strip(),
            "pincode": address.pincode
        } if is_valid else None
    )


@app.get("/address/{address_hash}", tags=["Address Validation"])
async def get_address_status(
    address_hash: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Get verification status for an address."""
    address = db.query(Address).filter(
        Address.address_hash == address_hash,
        Address.user_id == current_user.id
    ).first()
    
    if not address:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Address not found"
        )
    
    return {
        "address_hash": address_hash,
        "is_verified": address.is_verified,
        "verification_method": address.verification_method.value if address.verification_method else None,
        "confidence_score": address.confidence_score,
        "completeness_score": address.completeness_score,
        "digipin": address.digipin,
        "locality": address.locality,
        "city": address.city,
        "state": address.state,
        "pincode": address.pincode,
        "verified_at": address.verified_at.isoformat() if address.verified_at else None
    }


# ============================================================================
# Consent Management
# ============================================================================

@app.post("/consent/request", response_model=ConsentToken, tags=["Consent"])
async def request_consent(
    request: ConsentRequest,
    address_hash: str = Query(..., description="Hash of address to access"),
    db: Session = Depends(get_db)
):
    """
    Request access to address data.
    
    Third-party services use this to request consent for accessing address details.
    Returns a consent token that can be used with /address/fetch.
    """
    consent_service = get_consent_service(db)
    
    try:
        token = consent_service.request_consent(address_hash, request)
        return token
    except ConsentServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@app.get("/address/fetch", tags=["Consent"])
async def fetch_address_with_token(
    token: str = Query(..., description="Consent token"),
    db: Session = Depends(get_db)
):
    """
    Fetch address data using consent token.
    
    Only returns fields allowed by the granted scopes.
    """
    consent_service = get_consent_service(db)
    
    try:
        return consent_service.fetch_address_with_consent(token)
    except ConsentServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e)
        )


@app.delete("/consent/{token}", tags=["Consent"])
async def revoke_consent(
    token: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """Revoke a consent token (address owner only)."""
    consent_service = get_consent_service(db)
    
    try:
        consent_service.revoke_consent(token, str(current_user.id))
        return {"success": True, "message": "Consent revoked"}
    except ConsentServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@app.get("/consent/list/{address_hash}", tags=["Consent"])
async def list_consents(
    address_hash: str,
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """List all consents for an address (owner only)."""
    consent_service = get_consent_service(db)
    
    try:
        return consent_service.list_consents_for_address(
            address_hash, 
            str(current_user.id)
        )
    except ConsentServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ============================================================================
# DigiPin
# ============================================================================

class DigiPinLookupRequest(BaseModel):
    """Request for DigiPin lookup from coordinates."""
    latitude: float
    longitude: float


class DigiPinDecodeRequest(BaseModel):
    """Request for DigiPin decode."""
    digipin: str


@app.post("/digipin/lookup", tags=["DigiPin"])
async def lookup_digipin(request: DigiPinLookupRequest):
    """Generate DigiPin from GPS coordinates (no auth required for demo)."""
    digipin_service = get_digipin_service()
    
    try:
        result = await digipin_service.encode(request.latitude, request.longitude)
        return result
    except DigiPinServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@app.post("/digipin/decode", tags=["DigiPin"])
async def decode_digipin_post(request: DigiPinDecodeRequest):
    """Decode DigiPin to coordinates (no auth required for demo)."""
    digipin_service = get_digipin_service()
    
    try:
        result = await digipin_service.decode(request.digipin)
        return result
    except DigiPinServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@app.post("/digipin/encode", response_model=DigiPinResponse, tags=["DigiPin"])
async def encode_digipin(
    request: DigiPinRequest,
    current_user: User = Depends(get_current_active_user)
):
    """Generate DigiPin from coordinates."""
    digipin_service = get_digipin_service()
    
    try:
        return await digipin_service.encode(
            request.latitude, 
            request.longitude
        )
    except DigiPinServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


@app.get("/digipin/decode/{digipin}", response_model=DigiPinDecodeResponse, tags=["DigiPin"])
async def decode_digipin(
    digipin: str,
    current_user: User = Depends(get_current_active_user)
):
    """Get coordinates from DigiPin."""
    digipin_service = get_digipin_service()
    
    try:
        return await digipin_service.decode(digipin)
    except DigiPinServiceError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )


# ============================================================================
# Credentials
# ============================================================================

@app.get("/credentials/verify", tags=["Credentials"])
async def verify_credential(vc_jwt: str = Query(..., description="VC-JWT to verify")):
    """Verify a Verifiable Credential."""
    credential_service = get_credential_service()
    result = credential_service.verify_credential(vc_jwt)
    
    return {
        "valid": result["valid"],
        "issuer": result.get("issuer"),
        "subject": result.get("subject"),
        "expiration": result.get("expiration").isoformat() if result.get("expiration") else None,
        "error": result.get("error")
    }


@app.get("/credentials/jwk", tags=["Credentials"])
async def get_public_key():
    """Get issuer's public key in JWK format for external verification."""
    credential_service = get_credential_service()
    return credential_service.get_public_key_jwk()


# ============================================================================
# User
# ============================================================================

@app.get("/me", tags=["User"])
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user)
):
    """Get current user's profile."""
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "full_name": current_user.full_name,
        "is_verified": current_user.is_verified,
        "created_at": current_user.created_at.isoformat()
    }


@app.get("/me/addresses", tags=["User"])
async def list_my_addresses(
    current_user: User = Depends(get_current_active_user),
    db: Session = Depends(get_db)
):
    """List all addresses for current user."""
    addresses = db.query(Address).filter(
        Address.user_id == current_user.id
    ).all()
    
    return [
        {
            "address_hash": a.address_hash,
            "locality": a.locality,
            "city": a.city,
            "state": a.state,
            "pincode": a.pincode,
            "digipin": a.digipin,
            "is_verified": a.is_verified,
            "confidence_score": a.confidence_score,
            "created_at": a.created_at.isoformat()
        }
        for a in addresses
    ]


# ============================================================================
# Startup
# ============================================================================

@app.on_event("startup")
async def startup_event():
    """Initialize database tables on startup."""
    logger.info("Starting DHRUVA Address Validation System...")
    
    # Create tables if they don't exist
    # In production, use Alembic migrations instead
    Base.metadata.create_all(bind=engine)
    
    logger.info("Database tables initialized")
    logger.info("System ready")
