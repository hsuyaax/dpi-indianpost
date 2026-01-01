"""
DHRUVA Address Validation System - Validation Engine

Multi-factor address validation orchestrator.
"""

import hashlib
from datetime import datetime
from typing import Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
import pytz
import logging

from app.schemas import (
    AddressInput, 
    VerificationStatus, 
    VerificationMethodEnum
)
from app.services.pincode import PincodeService, get_pincode_service
from app.services.mapmyindia import MapMyIndiaService, get_mapmyindia_service, MapMyIndiaError
from app.services.digipin import DigiPinService, get_digipin_service, DigiPinServiceError

logger = logging.getLogger(__name__)

IST = pytz.timezone('Asia/Kolkata')


class ValidationEngine:
    """
    Multi-factor address validation.
    
    Validation layers:
    1. Syntax validation (format checks)
    2. Pincode-location consistency (India Post database)
    3. GIS consistency (MapMyIndia - if coordinates provided)
    4. Completeness scoring
    """
    
    # Required fields for completeness
    REQUIRED_FIELDS = ['recipient_name', 'house_number', 'street', 'locality', 
                       'city', 'state', 'pincode']
    OPTIONAL_FIELDS = ['landmark', 'coordinates']
    
    def __init__(self, db: Session):
        self.db = db
        self.pincode_service = get_pincode_service(db)
        
        # External services (initialized lazily)
        self._mapmyindia: Optional[MapMyIndiaService] = None
        self._digipin: Optional[DigiPinService] = None
    
    @property
    def mapmyindia(self) -> MapMyIndiaService:
        if self._mapmyindia is None:
            self._mapmyindia = get_mapmyindia_service()
        return self._mapmyindia
    
    @property
    def digipin(self) -> DigiPinService:
        if self._digipin is None:
            self._digipin = get_digipin_service()
        return self._digipin
    
    def normalize_address(self, address: AddressInput) -> str:
        """
        Create canonical string for hashing.
        
        Normalization:
        - Lowercase
        - Remove extra whitespace
        - Standard field order
        """
        components = [
            address.house_number.strip().lower(),
            address.street.strip().lower(),
            address.locality.strip().lower(),
            address.city.strip().lower(),
            address.state.strip().lower(),
            address.pincode,
            address.country.strip().lower()
        ]
        
        return "|".join(components)
    
    def generate_address_hash(self, address: AddressInput) -> str:
        """
        Generate SHA256 hash for address.
        
        This is the privacy-preserving DHRUVA ID.
        """
        normalized = self.normalize_address(address)
        return hashlib.sha256(normalized.encode('utf-8')).hexdigest()
    
    def calculate_completeness(self, address: AddressInput) -> float:
        """
        Calculate address completeness score (0.0 to 1.0).
        
        Required fields: 70% weight
        Optional fields: 30% weight
        """
        required_weight = 0.7
        optional_weight = 0.3
        
        # Check required fields
        required_filled = 0
        for field in self.REQUIRED_FIELDS:
            value = getattr(address, field, None)
            if value and str(value).strip():
                required_filled += 1
        
        required_score = required_filled / len(self.REQUIRED_FIELDS)
        
        # Check optional fields
        optional_filled = 0
        total_optional = len(self.OPTIONAL_FIELDS)
        
        if address.landmark and address.landmark.strip():
            optional_filled += 1
        if address.coordinates:
            optional_filled += 1
        
        optional_score = optional_filled / total_optional if total_optional > 0 else 0
        
        return (required_score * required_weight) + (optional_score * optional_weight)
    
    async def validate(self, address: AddressInput) -> Tuple[VerificationStatus, Optional[str]]:
        """
        Full address validation.
        
        Args:
            address: Address to validate
            
        Returns:
            Tuple of (VerificationStatus, DigiPin or None)
        """
        errors = []
        warnings = []
        digipin = None
        
        # 1. Syntax Validation
        syntax_valid = self._validate_syntax(address, errors)
        
        if not syntax_valid:
            return self._create_status(
                is_verified=False,
                method=VerificationMethodEnum.SYNTAX_CHECK,
                confidence=0.0,
                completeness=self.calculate_completeness(address),
                syntax_valid=False,
                pincode_valid=False,
                errors=errors
            ), None
        
        # 2. Pincode Validation
        pincode_result = self.pincode_service.validate_consistency(
            pincode=address.pincode,
            city=address.city,
            state=address.state
        )
        
        pincode_valid = pincode_result["valid"] and pincode_result["pincode_exists"]
        errors.extend(pincode_result.get("errors", []))
        warnings.extend(pincode_result.get("warnings", []))
        
        # 3. GIS Validation (if coordinates provided)
        gis_consistent = None
        gis_confidence = 0.0
        
        if address.coordinates:
            try:
                gis_result = await self.mapmyindia.validate_coordinates_match(
                    latitude=address.coordinates.latitude,
                    longitude=address.coordinates.longitude,
                    expected_pincode=address.pincode,
                    expected_city=address.city,
                    expected_state=address.state
                )
                
                gis_consistent = gis_result["is_consistent"]
                gis_confidence = gis_result["confidence"]
                errors.extend(gis_result.get("errors", []))
                
            except MapMyIndiaError as e:
                warnings.append(f"GIS validation failed: {e}")
                gis_consistent = None
        
        # 4. DigiPin Generation (if coordinates available)
        if address.coordinates:
            try:
                digipin_result = await self.digipin.encode(
                    address.coordinates.latitude,
                    address.coordinates.longitude
                )
                digipin = digipin_result.digipin
            except DigiPinServiceError as e:
                warnings.append(f"DigiPin generation failed: {e}")
        
        # 5. Calculate overall confidence
        confidence, method = self._calculate_confidence(
            pincode_valid=pincode_valid,
            gis_consistent=gis_consistent,
            gis_confidence=gis_confidence
        )
        
        completeness = self.calculate_completeness(address)
        
        # Final verification decision
        is_verified = confidence >= 0.5 and len(errors) == 0
        
        return self._create_status(
            is_verified=is_verified,
            method=method,
            confidence=confidence,
            completeness=completeness,
            syntax_valid=syntax_valid,
            pincode_valid=pincode_valid,
            gis_consistent=gis_consistent,
            errors=errors,
            warnings=warnings
        ), digipin
    
    def _validate_syntax(self, address: AddressInput, errors: list) -> bool:
        """Validate address syntax."""
        valid = True
        
        # Pincode format (already validated by Pydantic, but double-check)
        if not address.pincode or len(address.pincode) != 6:
            errors.append("Pincode must be exactly 6 digits")
            valid = False
        elif not address.pincode.isdigit():
            errors.append("Pincode must contain only digits")
            valid = False
        elif address.pincode[0] not in "12345678":
            errors.append("Pincode first digit must be 1-8")
            valid = False
        
        # Required fields
        if not address.recipient_name or len(address.recipient_name.strip()) < 2:
            errors.append("Recipient name is required (min 2 characters)")
            valid = False
        
        if not address.house_number or len(address.house_number.strip()) < 1:
            errors.append("House number is required")
            valid = False
        
        if not address.street or len(address.street.strip()) < 2:
            errors.append("Street name is required (min 2 characters)")
            valid = False
        
        return valid
    
    def _calculate_confidence(
        self,
        pincode_valid: bool,
        gis_consistent: Optional[bool],
        gis_confidence: float
    ) -> Tuple[float, VerificationMethodEnum]:
        """
        Calculate overall confidence score and determine verification method.
        """
        # Base confidence from pincode
        base_confidence = 0.5 if pincode_valid else 0.0
        
        # GIS boost
        if gis_consistent is not None:
            if gis_consistent:
                # Multi-factor verification
                confidence = base_confidence + (gis_confidence * 0.5)
                method = VerificationMethodEnum.MULTI_FACTOR
            else:
                # GIS contradiction reduces confidence
                confidence = base_confidence * 0.5
                method = VerificationMethodEnum.PINCODE_MATCH
        else:
            # No GIS data
            confidence = base_confidence
            method = VerificationMethodEnum.PINCODE_MATCH if pincode_valid else VerificationMethodEnum.INSUFFICIENT_DATA
        
        return min(confidence, 1.0), method
    
    def _create_status(
        self,
        is_verified: bool,
        method: VerificationMethodEnum,
        confidence: float,
        completeness: float,
        syntax_valid: bool,
        pincode_valid: bool,
        gis_consistent: Optional[bool] = None,
        errors: list = None,
        warnings: list = None
    ) -> VerificationStatus:
        """Create VerificationStatus object."""
        return VerificationStatus(
            is_verified=is_verified,
            verification_method=method,
            confidence_score=round(confidence, 2),
            completeness_score=round(completeness, 2),
            verified_at=datetime.now(IST),
            verifier_id="AAVA_SYSTEM",
            syntax_valid=syntax_valid,
            pincode_valid=pincode_valid,
            gis_consistent=gis_consistent,
            errors=errors or [],
            warnings=warnings or []
        )


def get_validation_engine(db: Session) -> ValidationEngine:
    """Create ValidationEngine instance."""
    return ValidationEngine(db)
