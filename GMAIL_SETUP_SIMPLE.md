# 📧 Simple Gmail Setup - Step by Step (Easy Version)

Gusto mo lang ma-send ang OTP code sa email. Ito ang easiest way:

---

## Option 1: RECOMMENDED - Use Gmail App Password (5 minutes)

### Step 1: Go to Google Account
1. Open this link: https://myaccount.google.com
2. Login with your Gmail

### Step 2: Go to Security Settings
1. Click **"Security"** on the left side menu
2. Look for **"2-Step Verification"** section
3. Click on it

### Step 3: Turn On 2-Step Verification (if OFF)
- If it says "2-Step Verification is OFF" → Click it
- Click **"Get Started"**
- They will ask for your phone number
- You'll get a code via SMS or call
- Enter the code
- Done! It will say "2-Step Verification is ON"

### Step 4: Go Back and Get App Password
1. Go back to Security: https://myaccount.google.com/security
2. Look for **"App passwords"** (will only show if 2FA is ON)
3. Click it
4. Select from dropdown:
   - First box: **"Mail"**
   - Second box: **"Windows Computer"**
5. Click **"Generate"**
6. **A yellow box appears with 16 letters and spaces like: `xxxx xxxx xxxx xxxx`**
7. **COPY this 16-character password**

### Step 5: Update app.py File
1. Open your project folder
2. Open **app.py** file
3. Find line ~109 (search for "MAIL_USERNAME")
4. You'll see:
```python
app.config['MAIL_USERNAME'] = "your_email@gmail.com"
app.config['MAIL_PASSWORD'] = "your_app_password"
```

5. Change it to:
```python
app.config['MAIL_USERNAME'] = "YOUR_GMAIL_ADDRESS@gmail.com"
app.config['MAIL_PASSWORD'] = "paste_16_character_password_here"
```

**EXAMPLE:**
If your Gmail is: `mark@gmail.com`
And your App Password is: `abcd efgh ijkl mnop`

Then change to:
```python
app.config['MAIL_USERNAME'] = "mark@gmail.com"
app.config['MAIL_PASSWORD'] = "abcd efgh ijkl mnop"
```

### Step 6: Save and Test
1. Press Ctrl+S to save app.py
2. Run your Flask app
3. Go to login page → Forgot Password
4. Enter email → Click "Send OTP"
5. Check your email for OTP code ✅

---

## Option 2: EASIEST - Use Test Email (If above is confusing)

If you don't have a Gmail account or don't want to do all that:

1. **Create a FREE Gmail account** (2 minutes):
   - Go to https://mail.google.com
   - Click "Create account"
   - Follow steps

2. **Use this new Gmail as the sender** (doesn't need 2FA):
   - Use it ONLY for sending OTP emails
   - Don't worry about security

3. **In app.py:**
```python
app.config['MAIL_USERNAME'] = "pho_laguna_noreply@gmail.com"  # New Gmail
app.config['MAIL_PASSWORD'] = "actual_password_of_new_gmail"   # Just use normal password
```

---

## Option 3: SIMPLEST - Disable Security (Testing Only)

⚠️ **NOT RECOMMENDED FOR PRODUCTION** - Only for testing locally

1. Go to: https://myaccount.google.com/lesssecureapps
2. Turn ON "Less secure app access"
3. Use in app.py:
```python
app.config['MAIL_USERNAME'] = "your_gmail@gmail.com"
app.config['MAIL_PASSWORD'] = "your_actual_gmail_password"
```

---

## Where to Find Line 109 in app.py?

1. Open app.py in VS Code
2. Press **Ctrl + G** (Go to Line)
3. Type **109**
4. Hit Enter
5. You'll jump to that line

---

## Example: Complete Update

**BEFORE:**
```python
app.config['MAIL_USERNAME'] = "your_email@gmail.com"
app.config['MAIL_PASSWORD'] = "your_app_password"
```

**AFTER (if your Gmail is mark@gmail.com and App Password is abcd efgh ijkl mnop):**
```python
app.config['MAIL_USERNAME'] = "mark@gmail.com"
app.config['MAIL_PASSWORD'] = "abcd efgh ijkl mnop"
```

---

## Test Email Example

When user enters email and clicks "Send OTP", they should receive:

```
From: mark@gmail.com
Subject: PHO Laguna - Password Reset OTP

---
Password Reset Request

Use this code to reset your password:

[123456]  ← 6-digit OTP code

Valid for 15 minutes only.
---
```

---

## Troubleshooting

### "An error occurred" message?

**Most Common Causes:**

1. **Wrong Gmail/Password** 
   - Double-check spelling
   - Copy-paste the 16-char password exactly

2. **2-Step Verification OFF**
   - App Passwords only work with 2FA enabled
   - Must turn ON 2-Step Verification first

3. **Haven't restarted app after updating app.py**
   - Stop Flask app (Ctrl+C)
   - Run it again: `python app.py`

4. **Space issue in password**
   - Google App Password has SPACES
   - Example: `abcd efgh ijkl mnop` (4 groups of 4)
   - Include the SPACES in app.py

---

## Quick Summary

**Option 1 (Recommended):**
1. Turn on 2-Step Verification
2. Get App Password (16 characters)
3. Put it in app.py
4. Done!

**Option 2 (Easiest):**
1. Create new free Gmail
2. Use normal password
3. Put it in app.py
4. Done!

---

**Choose ONE option above and follow it. Which one do you want to try?**
