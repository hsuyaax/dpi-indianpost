"""
DHRUVA Address Validation System - Setup Script

Generate required encryption keys and verify configuration.
"""

import secrets
import base64
import sys


def generate_encryption_key():
    """Generate AES-256 encryption key (32 bytes, base64 encoded)."""
    key = secrets.token_bytes(32)
    return base64.b64encode(key).decode()


def generate_jwt_secret():
    """Generate JWT secret key."""
    return secrets.token_urlsafe(32)


def generate_vc_signing_key():
    """Generate Ed25519 signing key for Verifiable Credentials."""
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
        
        key = Ed25519PrivateKey.generate()
        key_bytes = key.private_bytes_raw()
        return base64.b64encode(key_bytes).decode()
    except ImportError:
        print("Error: cryptography package not installed")
        print("Run: pip install cryptography")
        return None


def main():
    print("=" * 60)
    print("DHRUVA Address Validation System - Key Generator")
    print("=" * 60)
    print()
    
    # Generate keys
    encryption_key = generate_encryption_key()
    jwt_secret = generate_jwt_secret()
    vc_signing_key = generate_vc_signing_key()
    
    print("Copy these values to your .env file:")
    print("-" * 60)
    print()
    
    print(f"ENCRYPTION_KEY={encryption_key}")
    print()
    print(f"JWT_SECRET_KEY={jwt_secret}")
    print()
    
    if vc_signing_key:
        print(f"VC_SIGNING_KEY={vc_signing_key}")
    print()
    
    print("-" * 60)
    print()
    print("⚠️  IMPORTANT SECURITY NOTES:")
    print("1. Store these keys securely")
    print("2. Never commit .env to version control")
    print("3. Use different keys for production")
    print("4. Back up keys - data encrypted with them cannot be recovered")
    print()


if __name__ == "__main__":
    main()
