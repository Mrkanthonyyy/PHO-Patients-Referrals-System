#!/usr/bin/env python
"""
Final comprehensive upload test
"""
import requests
from PIL import Image
import io
import time

print("Waiting for Flask to be ready...")
time.sleep(1)

# Create test image with PIL
print("Creating test image...")
img = Image.new('RGB', (50, 50), color='green')
img_bytes = io.BytesIO()
img.save(img_bytes, format='PNG')
img_bytes.seek(0)

# Create session
session = requests.Session()

# Login
print("Logging in...")
login_resp = session.post('http://localhost:5000/login', data={
    'email': 'rhucavinti@gmail.com',
    'password': 'RHUPassword123!'
}, allow_redirects=False)
print(f"Login status code: {login_resp.status_code}")

if login_resp.status_code == 302:
    print("✓ Login successful")
else:
    print(f"✗ Login failed")
    print(f"Response: {login_resp.text[:200]}")
    exit(1)

# Upload
print("\n" + "=" * 60)
print("Uploading test image...")
print("=" * 60)
img_bytes.seek(0)
files = {'profile_picture': ('test.png', img_bytes, 'image/png')}
upload_resp = session.post('http://localhost:5000/rhu/upload-profile-picture', files=files)
print(f"Upload status code: {upload_resp.status_code}")
print(f"Response: {upload_resp.json()}")

print("\n" + "=" * 60)
print("Upload test complete!")
print("Check Flask console for detailed debug output above")
print("=" * 60)
