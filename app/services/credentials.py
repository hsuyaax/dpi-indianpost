"""
DHRUVA Address Validation System - Credential Service

W3C Verifiable Credential issuance with Ed25519 signing.
"""

import base64
import json
import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
import pytz
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
import jwt

from app.config import get_settings
from app.schemas import (
    VerifiableCredential, 
    CredentialSubject, 
    DhruvaCredentialResponse,
    VerificationStatus,
    VerificationMethodEnum
)

import logging

logger = logging.getLogger(__name__)

IST = pytz.timezone('Asia/Kolkata')


class CredentialServiceError(Exception):
    """Raised when credential operations fail."""
    pass


class CredentialService:
    """
    W3C Verifiable Credential issuance.
    
    Creates signed VC-JWT credentials for validated addresses.
    Uses Ed25519 for digital signatures.
    """
    
    # Credential validity period
    DEFAULT_VALIDITY_DAYS = 365
    
    def __init__(self):
        settings = get_settings()
        
        # Load signing key
        key_b64 = settings.vc_signing_key
        if not key_b64:
            raise CredentialServiceError(
                "VC_SIGNING_KEY environment variable is not set. "
                "Generate with: python -c \"from cryptography.hazmat.primitives.asymmetric.ed25519 "
                "import Ed25519PrivateKey; import base64; key = Ed25519PrivateKey.generate(); "
                "print(base64.b64encode(key.private_bytes_raw()).decode())\""
            )
        
        try:
            key_bytes = base64.b64decode(key_b64)
            self.private_key = Ed25519PrivateKey.from_private_bytes(key_bytes)
            self.public_key = self.private_key.public_key()
        except Exception as e:
            raise CredentialServiceError(f"Invalid VC_SIGNING_KEY: {e}")
        
        self.issuer_id = settings.vc_issuer_id
    
    def issue_credential(
        self,
        user_did: str,
        address_hash: str,
        locality: str,
        city: str,
        state: str,
        pincode: str,
        country: str,
        verification_status: VerificationStatus,
        digipin: Optional[str] = None,
        validity_days: int = None
    ) -> DhruvaCredentialResponse:
        """
        Issue a Verifiable Credential for a validated address.
        
        Args:
            user_did: Decentralized Identifier of the user
            address_hash: SHA256 hash of the address
            locality, city, state, pincode, country: Non-PII location data
            verification_status: Result of address validation
            digipin: Optional DigiPin geocode
            validity_days: Credential validity period
            
        Returns:
            DhruvaCredentialResponse with signed VC-JWT
        """
        now = datetime.now(IST)
        validity = validity_days or self.DEFAULT_VALIDITY_DAYS
        expiration = now + timedelta(days=validity)
        
        credential_id = f"urn:uuid:{uuid.uuid4()}"
        
        # Create credential subject
        subject = CredentialSubject(
            id=user_did,
            address_hash=address_hash,
            digipin=digipin,
            locality=locality,
            city=city,
            state=state,
            pincode=pincode,
            country=country,
            verification_method=verification_status.verification_method,
            confidence_score=verification_status.confidence_score
        )
        
        # Create Verifiable Credential
        vc = VerifiableCredential(
            id=credential_id,
            issuer=self.issuer_id,
            issuance_date=now,
            expiration_date=expiration,
            credential_subject=subject
        )
        
        # Sign as VC-JWT
        vc_jwt = self._sign_credential(vc)
        
        return DhruvaCredentialResponse(
            credential_id=credential_id,
            address_hash=address_hash,
            digipin=digipin,
            user_did=user_did,
            valid_from=now,
            valid_until=expiration,
            issuer=self.issuer_id,
            status=verification_status,
            vc_jwt=vc_jwt
        )
    
    def _sign_credential(self, vc: VerifiableCredential) -> str:
        """
        Sign Verifiable Credential as JWT.
        
        Uses Ed25519 algorithm (EdDSA).
        """
        # Prepare payload
        payload = {
            "iss": vc.issuer,
            "sub": vc.credential_subject.id,
            "jti": vc.id,
            "iat": int(vc.issuance_date.timestamp()),
            "exp": int(vc.expiration_date.timestamp()),
            "vc": {
                "@context": vc.context,
                "type": vc.type,
                "credentialSubject": {
                    "id": vc.credential_subject.id,
                    "addressHash": vc.credential_subject.address_hash,
                    "digipin": vc.credential_subject.digipin,
                    "locality": vc.credential_subject.locality,
                    "city": vc.credential_subject.city,
                    "state": vc.credential_subject.state,
                    "pincode": vc.credential_subject.pincode,
                    "country": vc.credential_subject.country,
                    "verificationMethod": vc.credential_subject.verification_method.value,
                    "confidenceScore": vc.credential_subject.confidence_score
                }
            }
        }
        
        # Get private key in PEM format for PyJWT
        private_pem = self.private_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.NoEncryption()
        )
        
        # Sign with Ed25519
        token = jwt.encode(
            payload,
            private_pem,
            algorithm="EdDSA"
        )
        
        return token
    
    def verify_credential(self, vc_jwt: str) -> Dict[str, Any]:
        """
        Verify a VC-JWT credential.
        
        Args:
            vc_jwt: Signed JWT token
            
        Returns:
            Dict with verification result and payload
        """
        try:
            # Get public key in PEM format
            public_pem = self.public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo
            )
            
            # Verify and decode
            payload = jwt.decode(
                vc_jwt,
                public_pem,
                algorithms=["EdDSA"],
                options={"require": ["exp", "iss", "sub"]}
            )
            
            return {
                "valid": True,
                "payload": payload,
                "issuer": payload.get("iss"),
                "subject": payload.get("sub"),
                "expiration": datetime.fromtimestamp(payload.get("exp"), tz=IST)
            }
            
        except jwt.ExpiredSignatureError:
            return {"valid": False, "error": "Credential has expired"}
        except jwt.InvalidTokenError as e:
            return {"valid": False, "error": f"Invalid credential: {e}"}
    
    def revoke_credential(self, credential_id: str) -> bool:
        """
        Mark a credential as revoked.
        
        In production, this would update a revocation registry.
        """
        # TODO: Implement revocation registry
        logger.info(f"Credential revoked: {credential_id}")
        return True
    
    def get_public_key_jwk(self) -> Dict[str, str]:
        """
        Get public key in JWK format for verification by third parties.
        """
        public_bytes = self.public_key.public_bytes_raw()
        
        return {
            "kty": "OKP",
            "crv": "Ed25519",
            "x": base64.urlsafe_b64encode(public_bytes).decode().rstrip("="),
            "use": "sig",
            "kid": f"{self.issuer_id}#key-1"
        }


# Singleton instance
_credential_service: Optional[CredentialService] = None


def get_credential_service() -> CredentialService:
    """Get or create credential service singleton."""
    global _credential_service
    if _credential_service is None:
        _credential_service = CredentialService()
    return _credential_service
