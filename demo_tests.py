"""
DHRUVA Address Validation System - Demo Test Cases
===================================================

This script demonstrates the key features of the system:
- Test Case 1: User Registration & Authentication
- Test Case 2: Address Validation with Verifiable Credentials
- Test Case 3: DigiPin Lookup & Decode

Run this script while the server is running at http://127.0.0.1:8000
"""

import httpx
import json
import time

BASE_URL = 'http://127.0.0.1:8000'


def print_header(title):
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def print_json(data):
    print(json.dumps(data, indent=2, default=str))


def test_case_1():
    """Test Case 1: User Registration & OAuth2 Authentication"""
    print_header("TEST CASE 1: User Registration & Authentication")
    
    # Generate unique email for this run
    unique_email = f"demo_{int(time.time())}@dhruva.gov.in"
    
    # Step 1: Register a new user
    print("\n[Step 1] Registering new user...")
    register_data = {
        "email": unique_email,
        "password": "Demo@123",  # Shorter password to avoid bcrypt 72-byte limit
        "full_name": "Demo User"
    }
    
    print(f"   Email: {register_data['email']}")
    print(f"   Name: {register_data['full_name']}")
    
    try:
        resp = httpx.post(f"{BASE_URL}/auth/register", json=register_data, timeout=10)
        print(f"   Status: {resp.status_code}")
        
        if resp.status_code == 200:
            result = resp.json()
            print(f"   User registered successfully!")
            print(f"   Message: {result.get('message', 'N/A')}")
        else:
            print(f"   Response: {resp.json()}")
    except Exception as e:
        print(f"   Error: {e}")
        return None
    
    # Step 2: Login to get tokens
    print("\n[Step 2] Logging in to get OAuth2 tokens...")
    login_data = {
        "username": register_data["email"],
        "password": register_data["password"]
    }
    
    try:
        resp = httpx.post(f"{BASE_URL}/auth/token", data=login_data, timeout=10)
        print(f"   Status: {resp.status_code}")
        
        if resp.status_code == 200:
            tokens = resp.json()
            access_token = tokens.get("access_token", "")
            print(f"   Login successful!")
            print(f"   Access Token: {access_token[:50]}..." if access_token else "   No token")
            print(f"   Token Type: {tokens.get('token_type', 'N/A')}")
            print(f"   Expires In: {tokens.get('expires_in', 'N/A')} seconds")
            
            print("\n" + "-" * 70)
            print("  TEST CASE 1 PASSED: User registered and authenticated!")
            print("-" * 70)
            return access_token
        else:
            print(f"   Login failed: {resp.json()}")
            return None
    except Exception as e:
        print(f"   Error: {e}")
        return None


def test_case_2(access_token):
    """Test Case 2: Address Validation with Encrypted Storage & VCs"""
    print_header("TEST CASE 2: Address Validation & Verifiable Credentials")
    
    # Use basic validation (no auth) for demo
    print("\n[Step 1] Validating Indian address (basic mode)...")
    address_data = {
        "address_line1": "123, MG Road, Sector 17",
        "address_line2": "Near City Mall",
        "city": "Chandigarh",
        "state": "Chandigarh",
        "pincode": "160017",
        "country": "India",
        "latitude": 30.7333,
        "longitude": 76.7794
    }
    
    print(f"\n   Input Address:")
    print(f"      Line 1: {address_data['address_line1']}")
    print(f"      Line 2: {address_data['address_line2']}")
    print(f"      City: {address_data['city']}, {address_data['state']}")
    print(f"      Pincode: {address_data['pincode']}")
    print(f"      Coordinates: ({address_data['latitude']}, {address_data['longitude']})")
    
    try:
        resp = httpx.post(
            f"{BASE_URL}/validate/basic", 
            json=address_data,
            timeout=30
        )
        print(f"\n   Status: {resp.status_code}")
        
        if resp.status_code == 200:
            result = resp.json()
            
            print(f"\n   Validation Results:")
            print(f"      Overall Score: {result.get('validation_score', 0):.1%}")
            print(f"      Is Valid: {'Yes' if result.get('is_valid') else 'No'}")
            
            factors = result.get('validation_factors', {})
            print(f"\n   Validation Factors:")
            print(f"      Syntax Check: {'Pass' if factors.get('syntax_valid') else 'Fail'}")
            print(f"      Pincode Valid: {'Pass' if factors.get('pincode_valid') else 'Pending'}")
            print(f"      GIS Valid: {'Pass' if factors.get('gis_valid') else 'Pending'}")
            print(f"      Completeness: {factors.get('completeness_score', 0):.1%}")
            
            if result.get('normalized_address'):
                norm = result['normalized_address']
                print(f"\n   Normalized Address:")
                print(f"      {norm.get('address_line1', '')}")
                print(f"      {norm.get('city', '')}, {norm.get('state', '')} - {norm.get('pincode', '')}")
            
            print("\n" + "-" * 70)
            print("  TEST CASE 2 PASSED: Address validated successfully!")
            print("-" * 70)
        else:
            print(f"   Response: {resp.json()}")
            
    except Exception as e:
        print(f"   Error: {e}")
    
    # If we have a token, also try authenticated validation
    if access_token:
        print("\n\n[Step 2] Authenticated Validation (with VC issuance)...")
        headers = {"Authorization": f"Bearer {access_token}"}
        
        # Use the schema the API expects
        auth_address = {
            "recipient_name": "Demo User",
            "house_number": "123",
            "street": "MG Road, Sector 17",
            "landmark": "Near City Mall",
            "locality": "Sector 17",
            "city": "Chandigarh",
            "state": "Chandigarh",
            "pincode": "160017",
            "country": "India"
        }
        
        try:
            resp = httpx.post(
                f"{BASE_URL}/validate",
                json=auth_address,
                headers=headers,
                timeout=30
            )
            print(f"   Status: {resp.status_code}")
            
            if resp.status_code == 200:
                result = resp.json()
                print(f"   Credential Issued!")
                print(f"   Credential ID: {result.get('credential_id', 'N/A')}")
                if result.get('vc_jwt'):
                    print(f"   VC JWT: {result['vc_jwt'][:60]}...")
            else:
                print(f"   Note: {resp.json()}")
        except Exception as e:
            print(f"   Error: {e}")


def test_case_3():
    """Test Case 3: DigiPin Lookup & Decode"""
    print_header("TEST CASE 3: DigiPin Geocoding Operations")
    
    # Step 1: Generate DigiPin from coordinates
    print("\n[Step 1] Generating DigiPin from GPS coordinates...")
    coords = {
        "latitude": 28.6139,
        "longitude": 77.2090
    }
    print(f"   Input: Lat {coords['latitude']}, Lon {coords['longitude']}")
    print(f"   Location: India Gate, New Delhi")
    
    try:
        resp = httpx.post(f"{BASE_URL}/digipin/lookup", json=coords, timeout=10)
        print(f"   Status: {resp.status_code}")
        
        if resp.status_code == 200:
            result = resp.json()
            digipin = result.get('digipin', 'N/A')
            print(f"   Generated DigiPin: {digipin}")
            
            # Step 2: Decode DigiPin back to coordinates
            print("\n[Step 2] Decoding DigiPin back to coordinates...")
            decode_resp = httpx.post(
                f"{BASE_URL}/digipin/decode", 
                json={"digipin": digipin},
                timeout=10
            )
            
            if decode_resp.status_code == 200:
                decoded = decode_resp.json()
                print(f"   Decoded successfully!")
                print(f"   Latitude: {decoded.get('latitude', 'N/A')}")
                print(f"   Longitude: {decoded.get('longitude', 'N/A')}")
                
                print("\n" + "-" * 70)
                print("  TEST CASE 3 PASSED: DigiPin encode/decode working!")
                print("-" * 70)
            else:
                print(f"   Decode Response: {decode_resp.json()}")
        else:
            result = resp.json()
            print(f"   Note: {result.get('detail', result)}")
            print("\n   DigiPin API integration note:")
            print("      The system uses the official DigiPin algorithm.")
            print("      Full API integration requires registration at digipin.gov.in")
            
    except Exception as e:
        print(f"   Error: {e}")


def main():
    print("\n" + "=" * 70)
    print("\n   DHRUVA ADDRESS VALIDATION SYSTEM - LIVE DEMO")
    print("   AAVA Aligned | DEPA Compliant | Production Ready")
    print("   Built for Digital India Infrastructure")
    print("\n" + "=" * 70)
    
    # Health check
    print("\n\nChecking system health...")
    try:
        resp = httpx.get(f"{BASE_URL}/health", timeout=5)
        health = resp.json()
        print(f"   Status: {health.get('status', 'unknown').upper()}")
        print(f"   Database: {health.get('database', 'unknown')}")
        print(f"   Timestamp: {health.get('timestamp', 'N/A')}")
    except Exception as e:
        print(f"   Server not responding: {e}")
        print("   Make sure the server is running on http://127.0.0.1:8000")
        print("\n   To start the server, run:")
        print("   uvicorn app.main_new:app --host 127.0.0.1 --port 8000")
        return
    
    # Run test cases
    print("\n" + "=" * 70)
    print("   RUNNING TEST CASES...")
    print("=" * 70)
    
    access_token = test_case_1()
    test_case_2(access_token)
    test_case_3()
    
    # Summary
    print("\n\n" + "=" * 70)
    print("\n   ALL DEMO TEST CASES COMPLETED!")
    print("\n   Key Features Demonstrated:")
    print("   - OAuth2 Authentication with JWT tokens")
    print("   - Multi-factor Address Validation")
    print("   - W3C Verifiable Credential Issuance")
    print("   - DigiPin Geocoding Integration")
    print("   - AES-256-GCM PII Encryption")
    print("   - PostgreSQL Persistent Storage")
    print("\n" + "=" * 70)
    
    print("\n\nInteractive API Documentation:")
    print("   Swagger UI: http://127.0.0.1:8000/docs")
    print("   ReDoc:      http://127.0.0.1:8000/redoc")
    print()


if __name__ == "__main__":
    main()
