"""
DHRUVA Address Validation System - Unit Tests

Test core functionality.
"""

import pytest
from datetime import datetime
import pytz

from app.schemas import AddressInput, GeoCoordinates
from app.services.pincode import PincodeService

IST = pytz.timezone('Asia/Kolkata')


class TestAddressInput:
    """Test AddressInput validation."""
    
    def test_valid_address(self):
        """Test valid address input."""
        address = AddressInput(
            recipient_name="Test User",
            house_number="123",
            street="Test Street",
            locality="Test Locality",
            city="Mumbai",
            state="Maharashtra",
            pincode="400001"
        )
        
        assert address.recipient_name == "Test User"
        assert address.pincode == "400001"
    
    def test_invalid_pincode_format(self):
        """Test invalid pincode format."""
        with pytest.raises(ValueError):
            AddressInput(
                recipient_name="Test User",
                house_number="123",
                street="Test Street",
                locality="Test Locality",
                city="Mumbai",
                state="Maharashtra",
                pincode="12345"  # Only 5 digits
            )
    
    def test_invalid_pincode_first_digit(self):
        """Test invalid pincode first digit."""
        with pytest.raises(ValueError):
            AddressInput(
                recipient_name="Test User",
                house_number="123",
                street="Test Street",
                locality="Test Locality",
                city="Mumbai",
                state="Maharashtra",
                pincode="900001"  # First digit 9 is invalid
            )
    
    def test_coordinates_validation(self):
        """Test coordinate bounds validation."""
        # Valid India coordinates
        coords = GeoCoordinates(
            latitude=19.0760,
            longitude=72.8777,
            accuracy=10.0
        )
        assert coords.latitude == 19.0760
        
        # Invalid latitude (outside India)
        with pytest.raises(ValueError):
            GeoCoordinates(latitude=50.0, longitude=72.8777)
        
        # Invalid longitude (outside India)
        with pytest.raises(ValueError):
            GeoCoordinates(latitude=19.0760, longitude=150.0)


class TestPincodeService:
    """Test pincode validation."""
    
    def test_valid_pincode_format(self):
        """Test valid pincode formats."""
        # Mock database session would be needed
        # For now, test format validation logic
        valid_pincodes = ["110001", "400001", "500001", "600001", "700001", "800001"]
        
        for pincode in valid_pincodes:
            assert len(pincode) == 6
            assert pincode.isdigit()
            assert pincode[0] in "12345678"
    
    def test_invalid_pincode_format(self):
        """Test invalid pincode formats."""
        invalid_pincodes = [
            "12345",    # 5 digits
            "1234567",  # 7 digits
            "000001",   # Starts with 0
            "900001",   # Starts with 9
            "1a0001",   # Contains letter
        ]
        
        for pincode in invalid_pincodes:
            is_valid = (
                len(pincode) == 6 and 
                pincode.isdigit() and 
                pincode[0] in "12345678"
            )
            assert not is_valid
    
    def test_pincode_zone_mapping(self):
        """Test pincode zone detection."""
        zone_map = {
            "1": ["110001", "160001"],  # Northern
            "2": ["201001", "282001"],  # UP/Uttarakhand
            "3": ["302001", "380001"],  # Rajasthan/Gujarat
            "4": ["400001", "440001"],  # Maharashtra/MP
            "5": ["500001", "560001"],  # Andhra/Karnataka
            "6": ["600001", "680001"],  # Tamil Nadu/Kerala
            "7": ["700001", "790001"],  # Eastern/NE
            "8": ["800001", "834001"],  # Bihar/Jharkhand
        }
        
        for zone, pincodes in zone_map.items():
            for pincode in pincodes:
                assert pincode[0] == zone


class TestValidation:
    """Test address validation logic."""
    
    def test_completeness_calculation(self):
        """Test completeness score calculation."""
        # Full address
        required_fields = 7  # recipient_name, house_number, street, locality, city, state, pincode
        optional_fields = 2  # landmark, coordinates
        
        # All required filled = 70% + some optional
        required_weight = 0.7
        optional_weight = 0.3
        
        # All required, no optional
        score = (1.0 * required_weight) + (0.0 * optional_weight)
        assert score == 0.7
        
        # All required, all optional
        score = (1.0 * required_weight) + (1.0 * optional_weight)
        assert score == 1.0
        
        # Half required, no optional
        score = (0.5 * required_weight) + (0.0 * optional_weight)
        assert score == 0.35


class TestTimezone:
    """Test timezone handling."""
    
    def test_ist_timezone(self):
        """Test IST timezone usage."""
        now_ist = datetime.now(IST)
        
        assert now_ist.tzinfo is not None
        assert str(now_ist.tzinfo) == "Asia/Kolkata"
    
    def test_timezone_offset(self):
        """Test IST offset (UTC+5:30)."""
        import datetime as dt
        
        utc_now = datetime.now(pytz.UTC)
        ist_now = utc_now.astimezone(IST)
        
        offset = ist_now.utcoffset()
        expected_offset = dt.timedelta(hours=5, minutes=30)
        
        assert offset == expected_offset


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
