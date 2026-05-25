# 🔐 Forgot Password OTP Setup Guide

## Problem: Email not sending

The forgot password feature requires Gmail SMTP credentials to send OTP codes. Follow these steps:

---

## Step 1: Enable 2-Factor Authentication on Gmail

1. Go to [myaccount.google.com](https://myaccount.google.com)
2. Click **"Security"** on the left menu
3. Scroll down to **"2-Step Verification"** and click it
4. Follow the steps to enable 2FA (you'll need your phone)

---

## Step 2: Create Google App Password

1. Go back to [myaccount.google.com/security](https://myaccount.google.com/security)
2. Click **"App passwords"** (only appears if 2FA is enabled)
3. Select:
   - **App**: "Mail"
   - **Device**: "Windows Computer"
4. Click **"Generate"**
5. Copy the 16-character password that appears

---

## Step 3: Update app.py

Open `app.py` and find this section (around line 109):

```python
# ---------------------- Flask-Mail ----------------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = "your_email@gmail.com"      # ← CHANGE THIS
app.config['MAIL_PASSWORD'] = "your_app_password"          # ← CHANGE THIS
mail = Mail(app)
```

**Replace with:**
```python
app.config['MAIL_USERNAME'] = "your_actual_email@gmail.com"        # Your Gmail address
app.config['MAIL_PASSWORD'] = "xxxx xxxx xxxx xxxx"                 # Paste 16-char password from Step 2
```

**Example:**
```python
app.config['MAIL_USERNAME'] = "markanthony@gmail.com"
app.config['MAIL_PASSWORD'] = "abcd efgh ijkl mnop"
```

---

## Step 4: Test It

1. Run your Flask app
2. Go to http://localhost:5000/login
3. Click **"Forgot password?"**
4. Enter your email
5. Check your email for the OTP code

✅ If you get an email, setup is complete!

---

## Troubleshooting

### Error: "An error occurred. Please try again"

**Check these:**

1. **Gmail credentials wrong?**
   - Verify `MAIL_USERNAME` and `MAIL_PASSWORD` are correct
   - Use 16-character App Password, NOT regular Gmail password

2. **Less secure apps blocked?**
   - Google may block if you use regular password
   - Must use App Password after 2FA is enabled

3. **Port/Server issues?**
   - Make sure these are exactly:
     ```python
     MAIL_SERVER = 'smtp.gmail.com'
     MAIL_PORT = 587
     MAIL_USE_TLS = True
     ```

4. **Check app logs**
   - Run in debug mode to see error messages
   - Terminal will show what went wrong

---

## Database Table

The system automatically creates the `password_reset_otp` table on first run. If it doesn't exist, you'll see errors. 

Check your database:
```sql
SELECT * FROM password_reset_otp;
```

If table doesn't exist, restart the app (it will auto-create).

---

## What Happens When User Clicks "Forgot Password"

1. **User enters email** → System checks if email exists
2. **Generate OTP** → 6-digit code valid for 15 minutes
3. **Send email** → Via Gmail SMTP
4. **User enters OTP** → Verifies identity
5. **Reset password** → User sets new password
6. **Login** → User can login with new password

---

## Email Template

Users receive an email that looks like this:

```
From: your_gmail@gmail.com
Subject: PHO Laguna - Password Reset OTP

---
Password Reset Request

We received a request to reset your password for your PHO Laguna account.

Use the OTP code below to proceed with resetting your password:

[000000]  ← 6-digit code in big text

This OTP is valid for 15 minutes only.

If you did not request a password reset, please ignore this email.
---
```

---

## Still Having Issues?

Add this to `app.py` to see detailed error messages:

```python
def send_otp_email(email, otp_code):
    try:
        msg = Message(...)
        mail.send(msg)
        print(f"✅ OTP sent successfully to {email}")  # ← Add this line
        return True
    except Exception as e:
        print(f"❌ Error sending OTP: {e}")  # ← Add this line
        return False
```

Then check your terminal for the actual error message.

---

**Need help?** The OTP flow is now fully integrated into your login page. Once Gmail is configured, it should work seamlessly! 🎉
