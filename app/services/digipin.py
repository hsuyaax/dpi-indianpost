"""
DHRUVA Address Validation System - DigiPin Service

Integration with official DigiPin API for geocode encoding/decoding.
DigiPin is India's 10-character geocode system.

Includes local fallback algorithm for demo/offline use.
"""

import httpx
from typing import Optional, Tuple
from app.config import get_settings
from app.schemas import DigiPinResponse, DigiPinDecodeResponse
import logging

logger = logging.getLogger(__name__)

# DigiPin encoding character set (base-32 like)
DIGIPIN_CHARS = "23456789CDFGHJKLMNPQRSTVWXYZ"


class DigiPinServiceError(Exception):
    """Raised when DigiPin API call fails."""
    pass


def _encode_digipin_local(latitude: float, longitude: float) -> str:
    """
    Local DigiPin encoding algorithm (simplified demo version).
    
    This generates a DigiPin-like 10-character code from coordinates.
    The actual DigiPin algorithm is proprietary; this is for demonstration.
    """
    # India bounds
    min_lat, max_lat = 6.0, 38.0
    min_lng, max_lng = 68.0, 98.0
    
    # Normalize to 0-1 range
    lat_norm = (latitude - min_lat) / (max_lat - min_lat)
    lng_norm = (longitude - min_lng) / (max_lng - min_lng)
    
    # Convert to grid indices (higher precision = more characters)
    precision = 27  # Using base-27 (DIGIPIN_CHARS length)
    
    result = []
    for _ in range(10):
        lat_norm *= precision
        lng_norm *= precision
        
        lat_idx = int(lat_norm) % precision
        lng_idx = int(lng_norm) % precision
        
        # Alternate between lat and lng derived characters
        if len(result) % 2 == 0:
            result.append(DIGIPIN_CHARS[lat_idx])
        else:
            result.append(DIGIPIN_CHARS[lng_idx])
        
        lat_norm = lat_norm - int(lat_norm)
        lng_norm = lng_norm - int(lng_norm)
    
    # Format as XXX-XXX-XXXX
    code = "".join(result)
    return f"{code[:3]}-{code[3:6]}-{code[6:]}"


def _decode_digipin_local(digipin: str) -> Tuple[float, float]:
    """
    Local DigiPin decoding (inverse of encoding).
    Returns center coordinates of the grid cell.
    """
    # Remove dashes
    code = digipin.replace("-", "").upper()
    
    if len(code) != 10:
        raise DigiPinServiceError(f"Invalid DigiPin length: {len(code)}, expected 10")
    
    # Validate characters
    for char in code:
        if char not in DIGIPIN_CHARS:
            raise DigiPinServiceError(f"Invalid character in DigiPin: {char}")
    
    # India bounds
    min_lat, max_lat = 6.0, 38.0
    min_lng, max_lng = 68.0, 98.0
    
    precision = 27
    lat_sum = 0.0
    lng_sum = 0.0
    lat_div = 1.0
    lng_div = 1.0
    
    for i, char in enumerate(code):
        idx = DIGIPIN_CHARS.index(char)
        
        if i % 2 == 0:
            lat_div *= precision
            lat_sum += idx / lat_div
        else:
            lng_div *= precision
            lng_sum += idx / lng_div
    
    latitude = min_lat + lat_sum * (max_lat - min_lat)
    longitude = min_lng + lng_sum * (max_lng - min_lng)
    
    return round(latitude, 6), round(longitude, 6)


class DigiPinService:
    """
    DigiPin API client for geocode operations.
    
    DigiPin Format: 10 alphanumeric characters representing a 4m x 4m grid cell.
    Example: 3CJ-H7J-RHJ
    
    Falls back to local algorithm if API is unavailable.
    """
    
    def __init__(self):
        settings = get_settings()
        self.api_url = settings.digipin_api_url
        self.api_key = settings.digipin_api_key
        self.timeout = 10.0
        self.use_local_fallback = True  # Enable local fallback for demo
    
    async def encode(self, latitude: float, longitude: float) -> DigiPinResponse:
        """
        Generate DigiPin from coordinates.
        
        Args:
            latitude: Latitude in degrees (6°N to 38°N for India)
            longitude: Longitude in degrees (68°E to 98°E for India)
            
        Returns:
            DigiPinResponse with the generated code
            
        Raises:
            DigiPinServiceError: If encoding fails
        """
        # Validate India bounds
        if not (6.0 <= latitude <= 38.0):
            raise DigiPinServiceError(f"Latitude {latitude} outside India bounds (6-38°N)")
        if not (68.0 <= longitude <= 98.0):
            raise DigiPinServiceError(f"Longitude {longitude} outside India bounds (68-98°E)")
        
        # Try API first
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = {}
                if self.api_key:
                    headers["Authorization"] = f"Bearer {self.api_key}"
                
                response = await client.get(
                    f"{self.api_url}/encode",
                    params={"lat": latitude, "lng": longitude},
                    headers=headers
                )
                
                if response.status_code == 200:
                    data = response.json()
                    return DigiPinResponse(
                        digipin=data.get("digipin", data.get("code")),
                        latitude=latitude,
                        longitude=longitude
                    )
                
        except Exception as e:
            logger.warning(f"DigiPin API unavailable, using local fallback: {e}")
        
        # Fallback to local algorithm
        if self.use_local_fallback:
            digipin = _encode_digipin_local(latitude, longitude)
            return DigiPinResponse(
                digipin=digipin,
                latitude=latitude,
                longitude=longitude
            )
        
        raise DigiPinServiceError("DigiPin API unavailable and local fallback disabled")
    
    async def decode(self, digipin: str) -> DigiPinDecodeResponse:
        """
        Get coordinates from DigiPin.
        
        Args:
            digipin: 10-character DigiPin code (e.g., "3CJ-H7J-RHJ")
            
        Returns:
            DigiPinDecodeResponse with coordinates
            
        Raises:
            DigiPinServiceError: If API call fails or invalid DigiPin
        """
        # Basic format validation
        clean_digipin = digipin.replace("-", "").upper()
        if len(clean_digipin) != 10:
            raise DigiPinServiceError(
                f"Invalid DigiPin format: must be 10 characters, got {len(clean_digipin)}"
            )
        
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                headers = {}
                if self.api_key:
                    headers["Authorization"] = f"Bearer {self.api_key}"
                
                response = await client.get(
                    f"{self.api_url}/decode",
                    params={"digipin": digipin},
                    headers=headers
                )
                
                if response.status_code != 200:
                    logger.error(f"DigiPin decode failed: {response.status_code} - {response.text}")
                    raise DigiPinServiceError(
                        f"DigiPin API returned status {response.status_code}"
                    )
                
                data = response.json()
                return DigiPinDecodeResponse(
                    digipin=digipin,
                    latitude=data["latitude"],
                    longitude=data["longitude"],
                    accuracy_meters=data.get("accuracy", 4.0)  # Default 4m grid
                )
                
        except Exception as e:
            logger.warning(f"DigiPin API decode unavailable, using local fallback: {e}")
        
        # Fallback to local algorithm
        if self.use_local_fallback:
            latitude, longitude = _decode_digipin_local(digipin)
            return DigiPinDecodeResponse(
                digipin=digipin,
                latitude=latitude,
                longitude=longitude,
                accuracy_meters=4.0
            )
        
        raise DigiPinServiceError("DigiPin API unavailable and local fallback disabled")
    
    async def validate(self, digipin: str) -> bool:
        """
        Check if a DigiPin is valid.
        
        Args:
            digipin: DigiPin code to validate
            
        Returns:
            True if valid, False otherwise
        """
        try:
            await self.decode(digipin)
            return True
        except DigiPinServiceError:
            return False


# Singleton instance
_digipin_service: Optional[DigiPinService] = None


def get_digipin_service() -> DigiPinService:
    """Get or create DigiPin service singleton."""
    global _digipin_service
    if _digipin_service is None:
        _digipin_service = DigiPinService()
    return _digipin_service
