"""
DHRUVA Address Validation System - Consent Management

DEPA-aligned consent flow for third-party data access.
"""

from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
import uuid
import pytz
from sqlalchemy.orm import Session

from app.db_models import Consent, Address, ConsentStatus
from app.schemas import ConsentRequest, ConsentToken, ConsentStatusEnum

import logging

logger = logging.getLogger(__name__)

IST = pytz.timezone('Asia/Kolkata')


class ConsentServiceError(Exception):
    """Raised when consent operations fail."""
    pass


class ConsentService:
    """
    DEPA-aligned consent management.
    
    Features:
    - Token-based consent grants
    - Scope filtering
    - Expiry management
    - Access logging
    """
    
    # Valid scopes for address access
    VALID_SCOPES = {
        'locality', 'city', 'state', 'pincode', 
        'full_address', 'digipin', 'verification_status'
    }
    
    # Scope mappings to actual fields
    SCOPE_FIELDS = {
        'locality': ['locality'],
        'city': ['city'],
        'state': ['state'],
        'pincode': ['pincode'],
        'digipin': ['digipin'],
        'full_address': [
            'recipient_name', 'house_number', 'street', 
            'landmark', 'locality', 'city', 'state', 
            'pincode', 'country'
        ],
        'verification_status': [
            'is_verified', 'verification_method', 
            'confidence_score', 'verified_at'
        ]
    }
    
    def __init__(self, db: Session):
        self.db = db
    
    def request_consent(
        self,
        address_hash: str,
        request: ConsentRequest
    ) -> ConsentToken:
        """
        Create a consent request for address access.
        
        In production, this would trigger a notification to the address owner.
        For demo, consent is auto-granted.
        
        Args:
            address_hash: Hash of the address to access
            request: Consent request details
            
        Returns:
            ConsentToken with access token
            
        Raises:
            ConsentServiceError: If address not found or invalid request
        """
        # Validate address exists
        address = self.db.query(Address).filter(
            Address.address_hash == address_hash
        ).first()
        
        if not address:
            raise ConsentServiceError(f"Address not found: {address_hash}")
        
        # Validate scopes
        invalid_scopes = set(request.scope) - self.VALID_SCOPES
        if invalid_scopes:
            raise ConsentServiceError(
                f"Invalid scopes: {invalid_scopes}. Valid: {self.VALID_SCOPES}"
            )
        
        # Generate consent token
        token_str = str(uuid.uuid4())
        now = datetime.now(IST)
        expires_at = now + timedelta(hours=request.expiry_hours)
        
        # Create consent record
        consent = Consent(
            address_id=address.id,
            requestor_id=request.requestor_id,
            requestor_name=request.requestor_name,
            purpose=request.purpose,
            consent_token=token_str,
            granted_scopes=request.scope,
            status=ConsentStatus.GRANTED,  # Auto-grant for demo
            requested_at=now,
            granted_at=now,
            expires_at=expires_at
        )
        
        self.db.add(consent)
        self.db.commit()
        self.db.refresh(consent)
        
        logger.info(
            f"Consent granted: {token_str[:16]}... for {request.requestor_id} "
            f"to access {address_hash[:16]}..."
        )
        
        return ConsentToken(
            token=token_str,
            status=ConsentStatusEnum.GRANTED,
            granted_scopes=request.scope,
            expires_at=expires_at,
            requestor_id=request.requestor_id,
            purpose=request.purpose
        )
    
    def validate_token(self, token: str) -> Consent:
        """
        Validate a consent token and return consent record.
        
        Args:
            token: Consent token string
            
        Returns:
            Consent record if valid
            
        Raises:
            ConsentServiceError: If token invalid or expired
        """
        consent = self.db.query(Consent).filter(
            Consent.consent_token == token
        ).first()
        
        if not consent:
            raise ConsentServiceError("Invalid consent token")
        
        # Check status
        if consent.status == ConsentStatus.REVOKED:
            raise ConsentServiceError("Consent has been revoked")
        
        if consent.status == ConsentStatus.DENIED:
            raise ConsentServiceError("Consent was denied")
        
        if consent.status != ConsentStatus.GRANTED:
            raise ConsentServiceError(f"Consent not granted: {consent.status}")
        
        # Check expiry
        now = datetime.now(IST)
        if consent.expires_at < now:
            consent.status = ConsentStatus.EXPIRED
            self.db.commit()
            raise ConsentServiceError("Consent token has expired")
        
        return consent
    
    def fetch_address_with_consent(
        self, 
        token: str
    ) -> Dict[str, Any]:
        """
        Fetch address data using consent token.
        
        Only returns fields allowed by granted scopes.
        
        Args:
            token: Valid consent token
            
        Returns:
            Dict with allowed address fields
        """
        from app.encryption import get_encryption_service
        
        consent = self.validate_token(token)
        address = consent.address
        
        if not address:
            raise ConsentServiceError("Address record not found")
        
        # Get encryption service for decrypting PII
        encryption = get_encryption_service()
        
        # Determine allowed fields based on scopes
        allowed_fields = set()
        for scope in consent.granted_scopes:
            allowed_fields.update(self.SCOPE_FIELDS.get(scope, []))
        
        # Build response with only allowed fields
        result = {}
        
        # Non-encrypted fields
        if 'locality' in allowed_fields:
            result['locality'] = address.locality
        if 'city' in allowed_fields:
            result['city'] = address.city
        if 'state' in allowed_fields:
            result['state'] = address.state
        if 'pincode' in allowed_fields:
            result['pincode'] = address.pincode
        if 'country' in allowed_fields:
            result['country'] = address.country
        if 'digipin' in allowed_fields:
            result['digipin'] = address.digipin
        
        # Encrypted fields (decrypt if allowed)
        if 'recipient_name' in allowed_fields:
            result['recipient_name'] = encryption.decrypt(
                address.recipient_name_encrypted
            )
        if 'house_number' in allowed_fields:
            result['house_number'] = encryption.decrypt(
                address.house_number_encrypted
            )
        if 'street' in allowed_fields:
            result['street'] = encryption.decrypt(
                address.street_encrypted
            )
        if 'landmark' in allowed_fields and address.landmark_encrypted:
            result['landmark'] = encryption.decrypt(
                address.landmark_encrypted
            )
        
        # Verification status
        if 'is_verified' in allowed_fields:
            result['is_verified'] = address.is_verified
        if 'verification_method' in allowed_fields:
            result['verification_method'] = (
                address.verification_method.value 
                if address.verification_method else None
            )
        if 'confidence_score' in allowed_fields:
            result['confidence_score'] = address.confidence_score
        if 'verified_at' in allowed_fields:
            result['verified_at'] = (
                address.verified_at.isoformat() 
                if address.verified_at else None
            )
        
        # Update access tracking
        consent.access_count += 1
        consent.last_accessed_at = datetime.now(IST)
        self.db.commit()
        
        logger.info(
            f"Address accessed via consent {token[:16]}... "
            f"by {consent.requestor_id} (access #{consent.access_count})"
        )
        
        return result
    
    def revoke_consent(self, token: str, user_id: str) -> bool:
        """
        Revoke a consent token.
        
        Args:
            token: Consent token to revoke
            user_id: User requesting revocation (must be address owner)
            
        Returns:
            True if revoked successfully
        """
        consent = self.db.query(Consent).filter(
            Consent.consent_token == token
        ).first()
        
        if not consent:
            raise ConsentServiceError("Consent token not found")
        
        # Verify ownership
        address = consent.address
        if str(address.user_id) != user_id:
            raise ConsentServiceError("Not authorized to revoke this consent")
        
        consent.status = ConsentStatus.REVOKED
        consent.revoked_at = datetime.now(IST)
        self.db.commit()
        
        logger.info(f"Consent revoked: {token[:16]}... by user {user_id}")
        return True
    
    def list_consents_for_address(
        self, 
        address_hash: str,
        user_id: str
    ) -> List[Dict[str, Any]]:
        """
        List all consents for an address.
        
        Args:
            address_hash: Address identifier
            user_id: Requesting user (must be owner)
            
        Returns:
            List of consent records
        """
        address = self.db.query(Address).filter(
            Address.address_hash == address_hash
        ).first()
        
        if not address:
            raise ConsentServiceError("Address not found")
        
        if str(address.user_id) != user_id:
            raise ConsentServiceError("Not authorized to view these consents")
        
        consents = self.db.query(Consent).filter(
            Consent.address_id == address.id
        ).order_by(Consent.requested_at.desc()).all()
        
        return [
            {
                "token": c.consent_token[:16] + "...",
                "requestor_id": c.requestor_id,
                "requestor_name": c.requestor_name,
                "purpose": c.purpose,
                "scopes": c.granted_scopes,
                "status": c.status.value,
                "granted_at": c.granted_at.isoformat() if c.granted_at else None,
                "expires_at": c.expires_at.isoformat(),
                "access_count": c.access_count
            }
            for c in consents
        ]


def get_consent_service(db: Session) -> ConsentService:
    """Create ConsentService instance."""
    return ConsentService(db)
