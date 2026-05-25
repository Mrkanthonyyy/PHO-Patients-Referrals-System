#!/usr/bin/env python
"""
Simple upload test
"""
import requests
from PIL import Image
import io

# Create test image
img = Image.new('RGB', (100, 100), color='blue')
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
})
print(f"Login: {login_resp.status_code}")

# Upload
print("\nUploading...")
img_bytes.seek(0)
files = {'profile_picture': ('test.png', img_bytes, 'image/png')}
upload_resp = session.post('http://localhost:5000/rhu/upload-profile-picture', files=files)
print(f"Upload: {upload_resp.status_code}")
print(f"Response: {upload_resp.text}")
