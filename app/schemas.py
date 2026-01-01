"""
DHRUVA Address Validation System - Pydantic Schemas

API request/response models with validation.
Separate from SQLAlchemy ORM models.
"""

from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field, EmailStr, field_validator
from enum import Enum
import re


# ============================================================================
# Enums
# ============================================================================

class VerificationMethodEnum(str, Enum):
    SYNTAX_CHECK = "SYNTAX_CHECK"
    GIS_MATCH = "GIS_MATCH"
    PINCODE_MATCH = "PINCODE_MATCH"
    MULTI_FACTOR = "MULTI_FACTOR"
    POSTAL_VERIFICATION = "POSTAL_VERIFICATION"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class CredentialStatusEnum(str, Enum):
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"
    SUSPENDED = "SUSPENDED"


class ConsentStatusEnum(str, Enum):
    PENDING = "PENDING"
    GRANTED = "GRANTED"
    DENIED = "DENIED"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


# ============================================================================
# Geo Coordinates
# ============================================================================

class GeoCoordinates(BaseModel):
    """GPS coordinates with accuracy."""
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Latitude in degrees")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Longitude in degrees")
    accuracy: Optional[float] = Field(None, ge=0, description="Accuracy in meters")
    
    @field_validator('latitude')
    @classmethod
    def validate_india_latitude(cls, v):
        # India roughly between 6°N to 38°N
        if not (6.0 <= v <= 38.0):
            raise ValueError("Latitude must be within India (6°N to 38°N)")
        return v
    
    @field_validator('longitude')
    @classmethod
    def validate_india_longitude(cls, v):
        # India roughly between 68°E to 98°E
        if not (68.0 <= v <= 98.0):
            raise ValueError("Longitude must be within India (68°E to 98°E)")
        return v


# ============================================================================
# Address Input/Output
# ============================================================================

class AddressInput(BaseModel):
    """Address submission for validation."""
    recipient_name: str = Field(..., min_length=2, max_length=255, description="Name of recipient")
    house_number: str = Field(..., min_length=1, max_length=50, description="House/Flat number")
    street: str = Field(..., min_length=2, max_length=255, description="Street name")
    landmark: Optional[str] = Field(None, max_length=255, description="Nearby landmark")
    locality: str = Field(..., min_length=2, max_length=255, description="Locality/Area name")
    city: str = Field(..., min_length=2, max_length=100, description="City name")
    state: str = Field(..., min_length=2, max_length=100, description="State name")
    pincode: str = Field(..., min_length=6, max_length=6, description="6-digit pincode")
    country: str = Field(default="India", max_length=50)
    coordinates: Optional[GeoCoordinates] = None
    
    @field_validator('pincode')
    @classmethod
    def validate_pincode(cls, v):
        if not re.match(r'^[1-8]\d{5}$', v):
            raise ValueError(
                "Invalid pincode format. Must be 6 digits, first digit 1-8"
            )
        return v
    
    @field_validator('recipient_name', 'street', 'locality', 'city', 'state')
    @classmethod
    def strip_and_validate(cls, v):
        if v:
            v = v.strip()
            # Basic sanitization - remove multiple spaces
            v = re.sub(r'\s+', ' ', v)
        return v


class AddressResponse(BaseModel):
    """Address data returned to authorized requestors."""
    recipient_name: Optional[str] = None
    house_number: Optional[str] = None
    street: Optional[str] = None
    landmark: Optional[str] = None
    locality: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    country: Optional[str] = None
    digipin: Optional[str] = None
    
    class Config:
        from_attributes = True


# ============================================================================
# Verification Status
# ============================================================================

class VerificationStatus(BaseModel):
    """Result of address verification."""
    is_verified: bool
    verification_method: VerificationMethodEnum
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    completeness_score: float = Field(..., ge=0.0, le=1.0)
    verified_at: datetime
    verifier_id: str
    
    # Detailed check results
    syntax_valid: bool = True
    pincode_valid: bool = False
    gis_consistent: Optional[bool] = None
    
    # Error details if any
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


# ============================================================================
# Verifiable Credential (W3C compliant)
# ============================================================================

class CredentialSubject(BaseModel):
    """The subject of a verifiable credential."""
    id: str  # DID of the user
    address_hash: str
    digipin: Optional[str] = None
    locality: str
    city: str
    state: str
    pincode: str
    country: str
    verification_method: VerificationMethodEnum
    confidence_score: float


class VerifiableCredential(BaseModel):
    """W3C Verifiable Credential structure."""
    context: List[str] = Field(
        alias="@context",
        default=[
            "https://www.w3.org/2018/credentials/v1",
            "https://dhruva.gov.in/credentials/address/v1"
        ]
    )
    id: str
    type: List[str] = ["VerifiableCredential", "AddressCredential"]
    issuer: str
    issuance_date: datetime = Field(alias="issuanceDate")
    expiration_date: datetime = Field(alias="expirationDate")
    credential_subject: CredentialSubject = Field(alias="credentialSubject")
    
    class Config:
        populate_by_name = True


class DhruvaCredentialResponse(BaseModel):
    """Response after successful address validation."""
    credential_id: str
    address_hash: str
    digipin: Optional[str] = None
    user_did: str
    valid_from: datetime
    valid_until: datetime
    issuer: str
    status: VerificationStatus
    vc_jwt: str  # The signed credential


# ============================================================================
# Consent Management
# ============================================================================

class ConsentRequest(BaseModel):
    """Third-party request for address access."""
    requestor_id: str = Field(..., min_length=1, max_length=255)
    requestor_name: Optional[str] = Field(None, max_length=255)
    purpose: str = Field(..., min_length=10, max_length=1000, description="Reason for access")
    scope: List[str] = Field(
        ..., 
        description="Fields requested: locality, city, state, pincode, full_address"
    )
    expiry_hours: int = Field(default=24, ge=1, le=720, description="Token validity in hours")
    
    @field_validator('scope')
    @classmethod
    def validate_scope(cls, v):
        valid_scopes = {'locality', 'city', 'state', 'pincode', 'full_address', 'digipin'}
        for scope in v:
            if scope not in valid_scopes:
                raise ValueError(f"Invalid scope: {scope}. Valid: {valid_scopes}")
        return v


class ConsentToken(BaseModel):
    """Token granted for address access."""
    token: str
    status: ConsentStatusEnum
    granted_scopes: List[str]
    expires_at: datetime
    requestor_id: str
    purpose: str


class ConsentGrant(BaseModel):
    """User's response to consent request."""
    consent_id: str
    grant: bool  # True to approve, False to deny
    scopes: Optional[List[str]] = None  # Can limit scopes


# ============================================================================
# OAuth2 / Authentication
# ============================================================================

class UserCreate(BaseModel):
    """New user registration."""
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=100)
    full_name: str = Field(..., min_length=2, max_length=255)
    
    @field_validator('password')
    @classmethod
    def validate_password(cls, v):
        if not re.search(r'[A-Z]', v):
            raise ValueError("Password must contain at least one uppercase letter")
        if not re.search(r'[a-z]', v):
            raise ValueError("Password must contain at least one lowercase letter")
        if not re.search(r'\d', v):
            raise ValueError("Password must contain at least one digit")
        return v


class UserLogin(BaseModel):
    """User login credentials."""
    email: EmailStr
    password: str


class Token(BaseModel):
    """OAuth2 token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    refresh_token: Optional[str] = None


class TokenPayload(BaseModel):
    """JWT token payload."""
    sub: str  # User ID
    exp: datetime
    iat: datetime
    scopes: List[str] = []


# ============================================================================
# API Response Wrappers
# ============================================================================

class APIResponse(BaseModel):
    """Standard API response wrapper."""
    success: bool
    message: str
    data: Optional[dict] = None
    errors: Optional[List[str]] = None
    timestamp: datetime


class ErrorResponse(BaseModel):
    """Error response structure."""
    success: bool = False
    error_code: str
    message: str
    details: Optional[List[str]] = None
    timestamp: datetime


# ============================================================================
# DigiPin
# ============================================================================

class DigiPinRequest(BaseModel):
    """Request to generate DigiPin from coordinates."""
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class DigiPinResponse(BaseModel):
    """DigiPin generation response."""
    digipin: str = Field(..., min_length=10, max_length=14)  # 10 chars + optional dashes
    latitude: float
    longitude: float


class DigiPinDecodeResponse(BaseModel):
    """DigiPin decode response (get coordinates from DigiPin)."""
    digipin: str
    latitude: float
    longitude: float
    accuracy_meters: float  # DigiPin grid cell size
