#!/usr/bin/env python3
"""
Test Gmail SMTP connection
Run this to verify your Gmail credentials work
"""

import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Gmail config - CHANGE THESE!
GMAIL_ADDRESS = "pholaguna25@gmail.com"
GMAIL_PASSWORD = "vksc nzqg ziph pyof"

print("🔍 Testing Gmail SMTP Connection...\n")
print(f"Email: {GMAIL_ADDRESS}")
print(f"Password: {'*' * len(GMAIL_PASSWORD)}\n")

try:
    print("Connecting to SMTP server...")
    server = smtplib.SMTP('smtp.gmail.com', 587)
    server.starttls()
    print("✅ Connected to smtp.gmail.com\n")
    
    print("Attempting login...")
    server.login(GMAIL_ADDRESS, GMAIL_PASSWORD)
    print("✅ Login successful!\n")
    
    print("✅✅✅ ALL TESTS PASSED! Your Gmail credentials work!")
    print("\nYou can now use this Gmail in your Flask app.")
    
    server.quit()
    
except smtplib.SMTPAuthenticationError as e:
    print(f"❌ Authentication Failed: {e}")
    print("\nFix options:")
    print("1. Enable 'Less secure app access': https://myaccount.google.com/lesssecureapps")
    print("2. Use Google App Password (requires 2-Step Verification)")
    print("3. Double-check email/password spelling")
    
except smtplib.SMTPException as e:
    print(f"❌ SMTP Error: {e}")
    
except Exception as e:
    print(f"❌ Error: {e}")
