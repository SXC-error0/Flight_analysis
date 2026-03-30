import requests
import hmac
import hashlib
import base64
import time
import urllib.parse

# Mapping Public (uid) to Secret (key) from screenshot and user input
key_pairs = [
    ('PKABDZMz-eASlaFvG', 'SlCtXoReOsO5e21pJ'), # User's verified pair
    ('PC3kOXg9ycraj-E8g', 'PY93avGe8AIkZkaTy'), # User's previous confusion
    ('PC3kOXg9ycraj-E8g', 'SOA5NQMVUsr2IBisc')  # Product 2 in screenshot
]

location = 'beijing'

def generate_signature(api_key, uid):
    ts = int(time.time())
    ttl = 1800
    params = f"ts={ts}&ttl={ttl}&uid={uid}"
    
    # HMAC-SHA1 encryption
    signature = hmac.new(api_key.encode('utf-8'), params.encode('utf-8'), hashlib.sha1).digest()
    signature = base64.b64encode(signature).decode('utf-8')
    signature = urllib.parse.quote(signature)
    return signature, ts, ttl

for uid, key in key_pairs:
    if key == '???': continue
    print(f"\nTesting Pair (UID: {uid}, Key: {key})")
    
    for host in ['api.seniverse.com', 'api.tpweather.cn']:
        print(f"  Host: {host}")
        # Test Method 1: key parameter
        url = f"https://{host}/v3/weather/now.json?key={key}&location={location}"
        try:
            res = requests.get(url, timeout=5)
            print(f"    Direct Key Status: {res.status_code}, Response: {res.text[:100]}")
        except Exception as e:
            print(f"    Direct Key Error: {e}")

        # Test Method 2: Signature
        sig, ts, ttl = generate_signature(key, uid)
        url_sig = f"https://{host}/v3/weather/now.json?location={location}&ts={ts}&ttl={ttl}&uid={uid}&sig={sig}"
        try:
            res = requests.get(url_sig, timeout=5)
            print(f"    Signature Status: {res.status_code}, Response: {res.text[:100]}")
        except Exception as e:
            print(f"    Signature Error: {e}")
