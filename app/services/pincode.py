"""
DHRUVA Address Validation System - Pincode Validation Service

Validates pincode-city-state consistency using India Post database.
"""

from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from app.db_models import Pincode
import logging
import re

logger = logging.getLogger(__name__)


class PincodeValidationError(Exception):
    """Raised when pincode validation fails."""
    pass


class PincodeService:
    """
    Pincode validation using India Post database.
    
    Features:
    - Pincode format validation
    - City/State consistency check
    - District lookup
    """
    
    # Valid first digits for Indian pincodes (1-8)
    VALID_FIRST_DIGITS = set("12345678")
    
    # State name mappings (common variations)
    STATE_ALIASES = {
        "andhra pradesh": ["ap", "andhra"],
        "arunachal pradesh": ["arunachal"],
        "assam": [],
        "bihar": [],
        "chhattisgarh": ["chattisgarh", "cg"],
        "goa": [],
        "gujarat": ["guj"],
        "haryana": ["hr"],
        "himachal pradesh": ["hp", "himachal"],
        "jharkhand": ["jh"],
        "karnataka": ["kar", "karnatak"],
        "kerala": ["ker"],
        "madhya pradesh": ["mp"],
        "maharashtra": ["mh", "maha"],
        "manipur": [],
        "meghalaya": [],
        "mizoram": [],
        "nagaland": [],
        "odisha": ["orissa"],
        "punjab": ["pb"],
        "rajasthan": ["raj", "rj"],
        "sikkim": [],
        "tamil nadu": ["tn", "tamilnadu"],
        "telangana": ["ts"],
        "tripura": [],
        "uttar pradesh": ["up"],
        "uttarakhand": ["uk", "uttaranchal"],
        "west bengal": ["wb", "bengal"],
        "delhi": ["new delhi", "ncr", "nct of delhi"],
        "jammu and kashmir": ["j&k", "jk", "jammu kashmir"],
        "ladakh": [],
        "chandigarh": [],
        "puducherry": ["pondicherry"],
        "andaman and nicobar islands": ["andaman", "a&n"],
        "dadra and nagar haveli and daman and diu": ["daman", "diu", "dadra"],
        "lakshadweep": [],
    }
    
    def __init__(self, db: Session):
        self.db = db
    
    def validate_format(self, pincode: str) -> Dict[str, Any]:
        """
        Validate pincode format.
        
        Args:
            pincode: 6-digit pincode string
            
        Returns:
            Dict with validation result and errors
        """
        result = {
            "valid": True,
            "errors": []
        }
        
        # Check length
        if len(pincode) != 6:
            result["valid"] = False
            result["errors"].append(f"Pincode must be 6 digits, got {len(pincode)}")
            return result
        
        # Check all digits
        if not pincode.isdigit():
            result["valid"] = False
            result["errors"].append("Pincode must contain only digits")
            return result
        
        # Check first digit (1-8 are valid for India)
        if pincode[0] not in self.VALID_FIRST_DIGITS:
            result["valid"] = False
            result["errors"].append(
                f"Invalid first digit: {pincode[0]}. "
                "Indian pincodes start with 1-8"
            )
            return result
        
        return result
    
    def lookup(self, pincode: str) -> List[Pincode]:
        """
        Look up pincode in database.
        
        Args:
            pincode: 6-digit pincode
            
        Returns:
            List of matching Pincode records (may have multiple offices)
        """
        return self.db.query(Pincode).filter(Pincode.pincode == pincode).all()
    
    def get_state_for_pincode(self, pincode: str) -> Optional[str]:
        """
        Get state name for a pincode.
        
        Args:
            pincode: 6-digit pincode
            
        Returns:
            State name or None if not found
        """
        record = self.db.query(Pincode).filter(
            Pincode.pincode == pincode
        ).first()
        
        return record.state if record else None
    
    def get_district_for_pincode(self, pincode: str) -> Optional[str]:
        """
        Get district name for a pincode.
        
        Args:
            pincode: 6-digit pincode
            
        Returns:
            District name or None if not found
        """
        record = self.db.query(Pincode).filter(
            Pincode.pincode == pincode
        ).first()
        
        return record.district if record else None
    
    def validate_consistency(
        self,
        pincode: str,
        city: Optional[str] = None,
        state: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Validate that pincode matches city/state.
        
        Args:
            pincode: 6-digit pincode
            city: City name to validate (optional)
            state: State name to validate (optional)
            
        Returns:
            Dict with validation results
        """
        result = {
            "valid": True,
            "pincode_exists": False,
            "state_match": None,
            "city_match": None,
            "actual_state": None,
            "actual_district": None,
            "errors": [],
            "warnings": []
        }
        
        # First check format
        format_check = self.validate_format(pincode)
        if not format_check["valid"]:
            result["valid"] = False
            result["errors"].extend(format_check["errors"])
            return result
        
        # Look up pincode
        records = self.lookup(pincode)
        
        if not records:
            result["pincode_exists"] = False
            result["warnings"].append(
                f"Pincode {pincode} not found in database. "
                "This may be a new pincode or data may be outdated."
            )
            return result
        
        result["pincode_exists"] = True
        result["actual_state"] = records[0].state
        result["actual_district"] = records[0].district
        
        # Validate state
        if state:
            state_normalized = state.lower().strip()
            actual_state_normalized = records[0].state.lower() if records[0].state else ""
            
            result["state_match"] = self._states_match(
                state_normalized, 
                actual_state_normalized
            )
            
            if not result["state_match"]:
                result["valid"] = False
                result["errors"].append(
                    f"State mismatch: provided '{state}', "
                    f"but pincode {pincode} belongs to '{records[0].state}'"
                )
        
        # Validate city/district
        if city:
            city_normalized = city.lower().strip()
            
            # Check against district and office names
            city_match = False
            for record in records:
                if record.district and city_normalized in record.district.lower():
                    city_match = True
                    break
                if record.office_name and city_normalized in record.office_name.lower():
                    city_match = True
                    break
                if record.taluk and city_normalized in record.taluk.lower():
                    city_match = True
                    break
            
            result["city_match"] = city_match
            
            if not city_match:
                # This is a warning, not an error (city names can vary)
                result["warnings"].append(
                    f"City '{city}' not directly matched with pincode {pincode}. "
                    f"District: {records[0].district}"
                )
        
        return result
    
    def _states_match(self, provided: str, actual: str) -> bool:
        """Check if two state names match (with alias support)."""
        if provided == actual:
            return True
        
        # Check aliases
        for canonical, aliases in self.STATE_ALIASES.items():
            if provided == canonical or provided in aliases:
                if actual == canonical or actual in aliases:
                    return True
                # Check if actual is the canonical
                if actual == canonical:
                    return True
        
        return False
    
    def get_pincode_zone(self, pincode: str) -> Dict[str, str]:
        """
        Get postal zone information from pincode.
        
        First digit indicates the zone:
        1 - Delhi, Haryana, Punjab, HP, J&K, Chandigarh
        2 - UP, Uttarakhand
        3 - Rajasthan, Gujarat, Daman & Diu, Dadra & Nagar Haveli
        4 - Maharashtra, Goa, MP, Chhattisgarh
        5 - Andhra, Karnataka, Telangana
        6 - Tamil Nadu, Kerala, Puducherry, Lakshadweep
        7 - West Bengal, Odisha, Arunachal, Assam, Manipur, Meghalaya, 
            Mizoram, Nagaland, Sikkim, Tripura, A&N
        8 - Bihar, Jharkhand
        """
        zones = {
            "1": "Northern Region (Delhi, Haryana, Punjab, HP, J&K, Chandigarh)",
            "2": "Northern Region (UP, Uttarakhand)",
            "3": "Western Region (Rajasthan, Gujarat)",
            "4": "Western Region (Maharashtra, Goa, MP, Chhattisgarh)",
            "5": "Southern Region (Andhra, Karnataka, Telangana)",
            "6": "Southern Region (Tamil Nadu, Kerala, Puducherry)",
            "7": "Eastern Region (WB, Odisha, NE States, A&N)",
            "8": "Eastern Region (Bihar, Jharkhand)",
        }
        
        if not pincode or len(pincode) < 1:
            return {"zone": "Unknown", "description": "Invalid pincode"}
        
        first_digit = pincode[0]
        return {
            "zone": first_digit,
            "description": zones.get(first_digit, "Unknown zone")
        }


# Factory function
def get_pincode_service(db: Session) -> PincodeService:
    """Create PincodeService instance with database session."""
    return PincodeService(db)
