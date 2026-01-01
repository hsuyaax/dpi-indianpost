"""
DHRUVA Address Validation System - MapMyIndia GIS Service

Integration with MapMyIndia API for geocoding and address validation.
"""

import httpx
from typing import Optional, Dict, Any, List
from app.config import get_settings
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


class MapMyIndiaError(Exception):
    """Raised when MapMyIndia API call fails."""
    pass


@dataclass
class GeocodingResult:
    """Result from geocoding operation."""
    latitude: float
    longitude: float
    formatted_address: str
    place_name: Optional[str]
    locality: Optional[str]
    city: Optional[str]
    state: Optional[str]
    pincode: Optional[str]
    confidence: float  # 0.0 to 1.0


@dataclass
class ReverseGeocodingResult:
    """Result from reverse geocoding operation."""
    formatted_address: str
    house_number: Optional[str]
    street: Optional[str]
    locality: Optional[str]
    city: Optional[str]
    district: Optional[str]
    state: Optional[str]
    pincode: Optional[str]


class MapMyIndiaService:
    """
    MapMyIndia API client for geocoding operations.
    
    Features:
    - Forward geocoding (address to coordinates)
    - Reverse geocoding (coordinates to address)
    - Address consistency validation
    """
    
    # MapMyIndia API endpoints
    BASE_URL = "https://apis.mappls.com/advancedmaps/v1"
    
    def __init__(self):
        settings = get_settings()
        self.api_key = settings.mapmyindia_api_key
        
        if not self.api_key:
            raise ValueError(
                "MAPMYINDIA_API_KEY environment variable is not set"
            )
        
        self.timeout = 30.0
    
    async def geocode(self, address: str) -> Optional[GeocodingResult]:
        """
        Convert address text to coordinates.
        
        Args:
            address: Full address string
            
        Returns:
            GeocodingResult or None if not found
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.BASE_URL}/{self.api_key}/geocode",
                    params={"address": address}
                )
                
                if response.status_code != 200:
                    logger.error(f"MapMyIndia geocode failed: {response.status_code}")
                    raise MapMyIndiaError(f"API returned status {response.status_code}")
                
                data = response.json()
                
                if not data.get("copResults") or len(data["copResults"]) == 0:
                    logger.info(f"No geocoding results for: {address}")
                    return None
                
                result = data["copResults"][0]
                
                return GeocodingResult(
                    latitude=float(result.get("latitude", 0)),
                    longitude=float(result.get("longitude", 0)),
                    formatted_address=result.get("formattedAddress", ""),
                    place_name=result.get("placeName"),
                    locality=result.get("locality"),
                    city=result.get("city"),
                    state=result.get("state"),
                    pincode=result.get("pincode"),
                    confidence=float(result.get("score", 0)) / 100.0
                )
                
        except httpx.TimeoutException:
            logger.error("MapMyIndia API timeout")
            raise MapMyIndiaError("MapMyIndia API request timed out")
        except httpx.RequestError as e:
            logger.error(f"MapMyIndia API request error: {e}")
            raise MapMyIndiaError(f"MapMyIndia API request failed: {e}")
    
    async def reverse_geocode(
        self, 
        latitude: float, 
        longitude: float
    ) -> Optional[ReverseGeocodingResult]:
        """
        Convert coordinates to address.
        
        Args:
            latitude: Latitude in degrees
            longitude: Longitude in degrees
            
        Returns:
            ReverseGeocodingResult or None if not found
        """
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                response = await client.get(
                    f"{self.BASE_URL}/{self.api_key}/rev_geocode",
                    params={"lat": latitude, "lng": longitude}
                )
                
                if response.status_code != 200:
                    logger.error(f"MapMyIndia reverse geocode failed: {response.status_code}")
                    raise MapMyIndiaError(f"API returned status {response.status_code}")
                
                data = response.json()
                
                if not data.get("results") or len(data["results"]) == 0:
                    logger.info(f"No reverse geocoding results for: {latitude}, {longitude}")
                    return None
                
                result = data["results"][0]
                
                return ReverseGeocodingResult(
                    formatted_address=result.get("formatted_address", ""),
                    house_number=result.get("houseNumber"),
                    street=result.get("street"),
                    locality=result.get("locality"),
                    city=result.get("city"),
                    district=result.get("district"),
                    state=result.get("state"),
                    pincode=result.get("pincode")
                )
                
        except httpx.TimeoutException:
            logger.error("MapMyIndia API timeout")
            raise MapMyIndiaError("MapMyIndia API request timed out")
        except httpx.RequestError as e:
            logger.error(f"MapMyIndia API request error: {e}")
            raise MapMyIndiaError(f"MapMyIndia API request failed: {e}")
    
    async def validate_coordinates_match(
        self,
        latitude: float,
        longitude: float,
        expected_pincode: str,
        expected_city: Optional[str] = None,
        expected_state: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Check if coordinates are consistent with address fields.
        
        Args:
            latitude, longitude: Coordinates to validate
            expected_pincode: Pincode that should match coordinates
            expected_city: Optional city to validate
            expected_state: Optional state to validate
            
        Returns:
            Dict with validation results and confidence score
        """
        result = {
            "is_consistent": False,
            "confidence": 0.0,
            "pincode_match": False,
            "city_match": None,
            "state_match": None,
            "actual_location": None,
            "errors": []
        }
        
        try:
            geo_result = await self.reverse_geocode(latitude, longitude)
            
            if not geo_result:
                result["errors"].append("Could not determine location from coordinates")
                return result
            
            result["actual_location"] = {
                "address": geo_result.formatted_address,
                "pincode": geo_result.pincode,
                "city": geo_result.city,
                "state": geo_result.state
            }
            
            # Check pincode
            if geo_result.pincode:
                result["pincode_match"] = geo_result.pincode == expected_pincode
                if not result["pincode_match"]:
                    result["errors"].append(
                        f"Pincode mismatch: expected {expected_pincode}, "
                        f"location shows {geo_result.pincode}"
                    )
            
            # Check city (fuzzy match)
            if expected_city and geo_result.city:
                result["city_match"] = self._fuzzy_match(
                    expected_city.lower(), 
                    geo_result.city.lower()
                )
            
            # Check state (fuzzy match)
            if expected_state and geo_result.state:
                result["state_match"] = self._fuzzy_match(
                    expected_state.lower(), 
                    geo_result.state.lower()
                )
            
            # Calculate overall confidence
            score = 0.0
            checks = 0
            
            if result["pincode_match"]:
                score += 0.5
            checks += 1
            
            if result["city_match"] is not None:
                if result["city_match"]:
                    score += 0.3
                checks += 1
            
            if result["state_match"] is not None:
                if result["state_match"]:
                    score += 0.2
                checks += 1
            
            result["confidence"] = score
            result["is_consistent"] = score >= 0.5
            
            return result
            
        except MapMyIndiaError as e:
            result["errors"].append(str(e))
            return result
    
    def _fuzzy_match(self, s1: str, s2: str) -> bool:
        """Simple fuzzy string matching."""
        # Direct match
        if s1 == s2:
            return True
        # One contains the other
        if s1 in s2 or s2 in s1:
            return True
        # Check common abbreviations for Indian states/cities
        return False


# Singleton instance
_mapmyindia_service: Optional[MapMyIndiaService] = None


def get_mapmyindia_service() -> MapMyIndiaService:
    """Get or create MapMyIndia service singleton."""
    global _mapmyindia_service
    if _mapmyindia_service is None:
        _mapmyindia_service = MapMyIndiaService()
    return _mapmyindia_service
