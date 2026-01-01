"""
DHRUVA Address Validation System - SQLAlchemy ORM Models

Database models with encrypted PII fields.
All timestamps are timezone-aware (IST).
"""

from datetime import datetime
from typing import Optional, List
import pytz
from sqlalchemy import (
    Column, String, Boolean, Float, DateTime, Text, 
    ForeignKey, Enum, Integer, JSON
)
from sqlalchemy.orm import relationship
from sqlalchemy.dialects.postgresql import UUID
import uuid
import enum

from app.database import Base


# Indian Standard Time
IST = pytz.timezone('Asia/Kolkata')


def now_ist() -> datetime:
    """Get current datetime in IST with timezone info."""
    return datetime.now(IST)


class VerificationMethod(str, enum.Enum):
    """How the address was verified."""
    SYNTAX_CHECK = "SYNTAX_CHECK"
    GIS_MATCH = "GIS_MATCH"
    PINCODE_MATCH = "PINCODE_MATCH"
    MULTI_FACTOR = "MULTI_FACTOR"
    POSTAL_VERIFICATION = "POSTAL_VERIFICATION"
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"


class CredentialStatus(str, enum.Enum):
    """Status of a verifiable credential."""
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"
    SUSPENDED = "SUSPENDED"


class ConsentStatus(str, enum.Enum):
    """Status of a consent request."""
    PENDING = "PENDING"
    GRANTED = "GRANTED"
    DENIED = "DENIED"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


class User(Base):
    """
    User account for OAuth2 authentication.
    """
    __tablename__ = "users"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    full_name = Column(String(255))  # Encrypted at application level
    is_active = Column(Boolean, default=True)
    is_verified = Column(Boolean, default=False)
    created_at = Column(DateTime(timezone=True), default=now_ist)
    updated_at = Column(DateTime(timezone=True), default=now_ist, onupdate=now_ist)
    
    # Relationships
    addresses = relationship("Address", back_populates="user")
    
    def __repr__(self):
        return f"<User {self.email}>"


class Address(Base):
    """
    Address record with encrypted PII fields.
    
    Encryption strategy:
    - Encrypted: recipient_name, house_number, street, landmark, coordinates
    - Plain: locality, city, state, pincode (needed for search/validation)
    - Hash: address_hash (for deduplication and lookups)
    """
    __tablename__ = "addresses"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True)
    
    # Privacy-preserving identifier (SHA256 hash)
    address_hash = Column(String(64), unique=True, nullable=False, index=True)
    
    # Encrypted PII fields (AES-256-GCM, stored as base64)
    recipient_name_encrypted = Column(Text, nullable=False)
    house_number_encrypted = Column(Text, nullable=False)
    street_encrypted = Column(Text, nullable=False)
    landmark_encrypted = Column(Text)  # Optional
    
    # Plain fields (needed for search and validation)
    locality = Column(String(255), nullable=False, index=True)
    city = Column(String(100), nullable=False, index=True)
    state = Column(String(100), nullable=False, index=True)
    pincode = Column(String(6), nullable=False, index=True)
    country = Column(String(50), default="India")
    
    # Geo data
    latitude_encrypted = Column(Text)  # Encrypted
    longitude_encrypted = Column(Text)  # Encrypted
    digipin = Column(String(10), index=True)  # DigiPin geocode
    
    # Verification
    is_verified = Column(Boolean, default=False)
    verification_method = Column(Enum(VerificationMethod))
    confidence_score = Column(Float)
    completeness_score = Column(Float)
    verified_at = Column(DateTime(timezone=True))
    verifier_id = Column(String(100))
    
    # Audit
    created_at = Column(DateTime(timezone=True), default=now_ist)
    updated_at = Column(DateTime(timezone=True), default=now_ist, onupdate=now_ist)
    last_verified_at = Column(DateTime(timezone=True))
    
    # Relationships
    user = relationship("User", back_populates="addresses")
    credentials = relationship("VerifiableCredential", back_populates="address")
    consents = relationship("Consent", back_populates="address")
    
    def __repr__(self):
        return f"<Address {self.address_hash[:16]}...>"


class VerifiableCredential(Base):
    """
    W3C Verifiable Credential for address proof.
    Stores the signed VC-JWT.
    """
    __tablename__ = "verifiable_credentials"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    credential_id = Column(String(100), unique=True, nullable=False, index=True)
    address_id = Column(UUID(as_uuid=True), ForeignKey("addresses.id"), nullable=False)
    
    # W3C VC fields
    issuer_did = Column(String(255), nullable=False)
    subject_did = Column(String(255), nullable=False)
    credential_type = Column(JSON)  # ["VerifiableCredential", "AddressCredential"]
    
    # The signed credential
    vc_jwt = Column(Text, nullable=False)  # Signed VC-JWT
    
    # Status
    status = Column(Enum(CredentialStatus), default=CredentialStatus.ACTIVE)
    valid_from = Column(DateTime(timezone=True), nullable=False)
    valid_until = Column(DateTime(timezone=True), nullable=False)
    
    # Audit
    issued_at = Column(DateTime(timezone=True), default=now_ist)
    revoked_at = Column(DateTime(timezone=True))
    revocation_reason = Column(String(255))
    
    # Relationship
    address = relationship("Address", back_populates="credentials")
    
    def __repr__(self):
        return f"<VerifiableCredential {self.credential_id}>"


class Consent(Base):
    """
    Consent token for third-party access to address data.
    Implements DEPA-aligned consent flow.
    """
    __tablename__ = "consents"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    address_id = Column(UUID(as_uuid=True), ForeignKey("addresses.id"), nullable=False)
    
    # Request details
    requestor_id = Column(String(255), nullable=False, index=True)
    requestor_name = Column(String(255))
    purpose = Column(Text, nullable=False)
    
    # Consent token
    consent_token = Column(String(100), unique=True, nullable=False, index=True)
    
    # Scope (which fields can be accessed)
    granted_scopes = Column(JSON)  # ["locality", "city", "state", "pincode"]
    
    # Status and timing
    status = Column(Enum(ConsentStatus), default=ConsentStatus.PENDING)
    requested_at = Column(DateTime(timezone=True), default=now_ist)
    granted_at = Column(DateTime(timezone=True))
    expires_at = Column(DateTime(timezone=True), nullable=False)
    revoked_at = Column(DateTime(timezone=True))
    
    # Usage tracking
    access_count = Column(Integer, default=0)
    last_accessed_at = Column(DateTime(timezone=True))
    
    # Relationship
    address = relationship("Address", back_populates="consents")
    
    def __repr__(self):
        return f"<Consent {self.consent_token[:16]}... for {self.requestor_id}>"


class Pincode(Base):
    """
    India Post pincode database.
    Loaded from static data (data.gov.in).
    """
    __tablename__ = "pincodes"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    pincode = Column(String(6), nullable=False, index=True)
    office_name = Column(String(255))
    office_type = Column(String(50))  # BO, SO, HO
    delivery_status = Column(String(50))
    division_name = Column(String(100))
    region_name = Column(String(100))
    circle_name = Column(String(100))
    taluk = Column(String(100))
    district = Column(String(100), index=True)
    state = Column(String(100), nullable=False, index=True)
    
    def __repr__(self):
        return f"<Pincode {self.pincode} - {self.office_name}>"


class AuditLog(Base):
    """
    Audit log for security-relevant events.
    """
    __tablename__ = "audit_logs"
    
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    timestamp = Column(DateTime(timezone=True), default=now_ist, index=True)
    
    # Event details
    event_type = Column(String(50), nullable=False, index=True)
    actor_id = Column(String(255), index=True)  # User ID or system
    actor_ip = Column(String(45))  # IPv6 compatible
    
    # Target
    resource_type = Column(String(50))  # address, consent, credential
    resource_id = Column(String(100))
    
    # Details
    action = Column(String(50))  # create, read, update, delete
    status = Column(String(20))  # success, failure
    details = Column(JSON)
    
    def __repr__(self):
        return f"<AuditLog {self.event_type} at {self.timestamp}>"
