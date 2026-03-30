import requests
import json

keys = [
    '431cee63acf045388144ee9fedabf301', # Screenshot Key
    '0981af561ded452eb0c3ccda4884e05a'  # User's recent change
]

hosts = [
    'devapi.qweather.com',
    'api.qweather.com'
]

geo_hosts = [
    'geoapi.qweather.com'
]

locations = [
    '101010100',  # Beijing ID
    'beijing',    # Beijing Name
    '110100'      # Beijing Adcode
]

for key in keys:
    print(f"\nTesting Key: {key}")
    for location in locations:
        print(f"  Testing Location: {location}")
        
        # Test GeoAPI variations
        for g_host in geo_hosts:
            for g_path in ['/v2/city/lookup', '/geo/v2/city/lookup']:
                geo_url = f"https://{g_host}{g_path}?location={location}&key={key}"
                try:
                    res = requests.get(geo_url, timeout=5)
                    print(f"    GeoAPI (https://{g_host}{g_path}) Status: {res.status_code}, Response: {res.text[:100]}")
                except Exception as e:
                    print(f"    GeoAPI Error: {e}")

        for host in hosts:
            for proto in ['http', 'https']:
                weather_url = f"{proto}://{host}/v7/weather/now?location={location}&key={key}"
                try:
                    res = requests.get(weather_url, timeout=5)
                    print(f"    WeatherNow ({proto}://{host}) Status: {res.status_code}, Response: {res.text[:100]}")
                except Exception as e:
                    print(f"    WeatherNow ({proto}://{host}) Error: {e}")
