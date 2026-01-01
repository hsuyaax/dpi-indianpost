"""
DHRUVA Address Validation System - Encryption Service

AES-256-GCM encryption for PII fields.
All encryption keys are loaded from environment variables.
"""

import base64
import os
from typing import Optional
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from app.config import get_settings


class EncryptionService:
    """
    Handles AES-256-GCM encryption/decryption for PII fields.
    
    Security properties:
    - Authenticated encryption (prevents tampering)
    - Unique nonce per encryption
    - Key loaded from environment variable
    """
    
    def __init__(self):
        settings = get_settings()
        key_b64 = settings.encryption_key
        
        if not key_b64:
            raise ValueError(
                "ENCRYPTION_KEY environment variable is not set. "
                "Generate with: python -c \"import secrets, base64; "
                "print(base64.b64encode(secrets.token_bytes(32)).decode())\""
            )
        
        try:
            self.key = base64.b64decode(key_b64)
            if len(self.key) != 32:
                raise ValueError("ENCRYPTION_KEY must be exactly 32 bytes (256 bits)")
        except Exception as e:
            raise ValueError(f"Invalid ENCRYPTION_KEY format: {e}")
        
        self.aesgcm = AESGCM(self.key)
    
    def encrypt(self, plaintext: str) -> str:
        """
        Encrypt a string using AES-256-GCM.
        
        Returns: Base64 encoded string containing nonce + ciphertext + tag
        """
        if not plaintext:
            return ""
        
        # Generate random 12-byte nonce (recommended for GCM)
        nonce = os.urandom(12)
        
        # Encrypt
        ciphertext = self.aesgcm.encrypt(
            nonce,
            plaintext.encode('utf-8'),
            None  # No additional authenticated data
        )
        
        # Combine nonce + ciphertext for storage
        combined = nonce + ciphertext
        return base64.b64encode(combined).decode('utf-8')
    
    def decrypt(self, encrypted_data: str) -> str:
        """
        Decrypt an AES-256-GCM encrypted string.
        
        Args:
            encrypted_data: Base64 encoded string containing nonce + ciphertext + tag
            
        Returns: Decrypted plaintext string
        
        Raises:
            ValueError: If decryption fails (tampered or wrong key)
        """
        if not encrypted_data:
            return ""
        
        try:
            combined = base64.b64decode(encrypted_data)
            
            # Extract nonce (first 12 bytes) and ciphertext
            nonce = combined[:12]
            ciphertext = combined[12:]
            
            # Decrypt and verify
            plaintext = self.aesgcm.decrypt(nonce, ciphertext, None)
            return plaintext.decode('utf-8')
        
        except Exception as e:
            raise ValueError(f"Decryption failed: {e}")
    
    def encrypt_optional(self, plaintext: Optional[str]) -> Optional[str]:
        """Encrypt if value is not None."""
        if plaintext is None:
            return None
        return self.encrypt(plaintext)
    
    def decrypt_optional(self, encrypted_data: Optional[str]) -> Optional[str]:
        """Decrypt if value is not None."""
        if encrypted_data is None:
            return None
        return self.decrypt(encrypted_data)


# Singleton instance
_encryption_service: Optional[EncryptionService] = None


def get_encryption_service() -> EncryptionService:
    """Get or create encryption service singleton."""
    global _encryption_service
    if _encryption_service is None:
        _encryption_service = EncryptionService()
    return _encryption_service
