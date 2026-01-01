"""
DHRUVA Address Validation System - Services Package
"""

from app.services.digipin import DigiPinService, get_digipin_service, DigiPinServiceError
from app.services.mapmyindia import MapMyIndiaService, get_mapmyindia_service, MapMyIndiaError
from app.services.pincode import PincodeService, get_pincode_service
from app.services.validation import ValidationEngine, get_validation_engine
from app.services.credentials import CredentialService, get_credential_service
from app.services.consent import ConsentService, get_consent_service, ConsentServiceError

__all__ = [
    "DigiPinService",
    "get_digipin_service",
    "DigiPinServiceError",
    "MapMyIndiaService",
    "get_mapmyindia_service",
    "MapMyIndiaError",
    "PincodeService",
    "get_pincode_service",
    "ValidationEngine",
    "get_validation_engine",
    "CredentialService",
    "get_credential_service",
    "ConsentService",
    "get_consent_service",
    "ConsentServiceError",
]
