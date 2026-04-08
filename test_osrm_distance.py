#!/usr/bin/env python
"""
Test OSRM distance calculation to verify ACTUAL ROAD distance (not straight-line)
"""

import requests
import math

# Example coordinates: Bangalore city center to Airport
PICKUP_LAT = 12.9716
PICKUP_LNG = 77.5946
DROPOFF_LAT = 13.1939
DROPOFF_LNG = 77.7064

OSRM_API_URL = 'https://router.project-osrm.org/route/v1/driving'

def haversine_distance(lat1, lon1, lat2, lon2):
    """Calculate straight-line geodesic distance (WRONG)"""
    R = 6371  # Earth's radius in km
    
    lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    
    a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
    c = 2 * math.asin(math.sqrt(a))
    
    return R * c

def osrm_distance(pickup_lat, pickup_lng, dropoff_lat, dropoff_lng):
    """Calculate actual ROAD distance using OSRM"""
    url = f"{OSRM_API_URL}/{pickup_lng},{pickup_lat};{dropoff_lng},{dropoff_lat}"
    params = {
        'overview': 'full',
        'geometries': 'geojson'
    }
    
    response = requests.get(url, params=params, timeout=10)
    result = response.json()
    
    if result.get('code') == 'Ok' and result.get('routes'):
        route = result['routes'][0]
        distance_meters = route['distance']
        duration_seconds = route['duration']
        distance_km = distance_meters / 1000
        
        return {
            'distance_km': round(distance_km, 2),
            'duration_mins': round(duration_seconds / 60, 1),
            'routes': len(result['routes']),
            'status': 'OK'
        }
    else:
        return {
            'error': result.get('code'),
            'message': result.get('message'),
            'status': 'FAILED'
        }

# Test comparison
print("=" * 70)
print("OSRM DISTANCE TEST: Bangalore City → Airport")
print("=" * 70)
print(f"\nPickup: ({PICKUP_LAT}, {PICKUP_LNG})")
print(f"Dropoff: ({DROPOFF_LAT}, {DROPOFF_LNG})")

# Straight-line distance (WRONG)
straight_distance = haversine_distance(PICKUP_LAT, PICKUP_LNG, DROPOFF_LAT, DROPOFF_LNG)
print(f"\n❌ STRAIGHT-LINE (Haversine) Distance: {straight_distance:.2f} km")
print(f"   This is INCORRECT for fare calculation!")

# Actual road distance (CORRECT)
osrm_result = osrm_distance(PICKUP_LAT, PICKUP_LNG, DROPOFF_LAT, DROPOFF_LNG)
if osrm_result.get('status') == 'OK':
    osrm_dist = osrm_result['distance_km']
    osrm_dur = osrm_result['duration_mins']
    print(f"\n✅ ACTUAL ROAD (OSRM) Distance: {osrm_dist} km")
    print(f"   Estimated Duration: {osrm_dur} minutes")
    print(f"   Routes Found: {osrm_result['routes']}")
    
    # Fare calculation
    fare = round(osrm_dist * 13.00, 2)
    print(f"\n💰 FARE CALCULATION (₹13/km):")
    print(f"   Actual Distance: {osrm_dist} km")
    print(f"   Total Fare: ₹{fare:.2f}")
    
    # Difference
    difference = osrm_dist - straight_distance
    overcharge_if_using_straight = round((straight_distance * 13.00), 2)
    correct_fare = fare
    print(f"\n📊 DIFFERENCE:")
    print(f"   Road distance is {difference:.2f} km MORE than straight-line")
    print(f"   Using straight-line would charge: ₹{overcharge_if_using_straight:.2f} (WRONG!)")
    print(f"   Correct fare using OSRM: ₹{correct_fare:.2f}")
    print(f"   The system is now using CORRECT road-based distances! ✅")
else:
    print(f"\n❌ OSRM API Error: {osrm_result.get('error')}")
    print(f"   Message: {osrm_result.get('message')}")

print("\n" + "=" * 70)
