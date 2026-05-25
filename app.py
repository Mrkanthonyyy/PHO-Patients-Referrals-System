import os, json, secrets
import time
import math
from datetime import datetime, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, send_file, send_from_directory, make_response
import io
import csv
from flask_mysqldb import MySQL
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from flask_bcrypt import Bcrypt
from flask_login import LoginManager, UserMixin, login_user, logout_user, login_required, current_user
from flask_mail import Mail, Message
from werkzeug.utils import secure_filename
import random
import string
import MySQLdb.cursors 

app = Flask(__name__)
app.secret_key = "secretkey123"

# ---------------------- MySQL Config ----------------------

app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = ''
app.config['MYSQL_DB'] = 'referral_system'

mysql = MySQL(app)
bcrypt = Bcrypt(app)

# Add missing columns if not exists
def init_db():
    try:
        cur = mysql.connection.cursor()
        # Add return_reason column
        try:
            cur.execute("ALTER TABLE referrals ADD COLUMN return_reason TEXT NULL")
        except Exception:
            pass
        
        # Add missing patient information columns
        try:
            cur.execute("ALTER TABLE referrals ADD COLUMN gender VARCHAR(10) NULL")
        except Exception:
            pass
        
        try:
            cur.execute("ALTER TABLE referrals ADD COLUMN age INT NULL")
        except Exception:
            pass
        
        try:
            cur.execute("ALTER TABLE referrals ADD COLUMN province VARCHAR(255) NULL")
        except Exception:
            pass
        
        try:
            cur.execute("ALTER TABLE referrals ADD COLUMN municipality VARCHAR(255) NULL")
        except Exception:
            pass
        
        try:
            cur.execute("ALTER TABLE referrals ADD COLUMN barangay VARCHAR(255) NULL")
        except Exception:
            pass
        
        try:
            cur.execute("ALTER TABLE referrals ADD COLUMN street_address VARCHAR(255) NULL")
        except Exception:
            pass

        try:
            cur.execute("ALTER TABLE users ADD COLUMN profile_picture VARCHAR(255) NULL")
        except Exception:
            pass
        
        # Create OTP table for password reset
        try:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS password_reset_otp (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    email VARCHAR(255) NOT NULL,
                    otp_code VARCHAR(6) NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    expires_at TIMESTAMP NULL,
                    is_verified BOOLEAN DEFAULT FALSE,
                    FOREIGN KEY (user_id) REFERENCES users(id),
                    INDEX (email),
                    INDEX (otp_code)
                )
            """)
        except Exception:
            pass
        
        mysql.connection.commit()
        cur.close()
    except Exception:
        pass

try:
    init_db()
except Exception:
    pass

# ---------------------- Flask-Login ----------------------
login_manager = LoginManager(app)
login_manager.login_view = "login"

# provide hospital_id to all templates (fallback to current_user.hospital_id)
@app.context_processor
def inject_hospital_id():
    try:
        return {"hospital_id": getattr(current_user, "hospital_id", None)}
    except Exception:
        return {"hospital_id": None}

# ---------------------- Flask-Mail ----------------------
app.config['MAIL_SERVER'] = 'smtp.gmail.com'
app.config['MAIL_PORT'] = 587
app.config['MAIL_USE_TLS'] = True
app.config['MAIL_USERNAME'] = "pholaguna25@gmail.com"
app.config['MAIL_PASSWORD'] = "vksc nzqg ziph pyof"
app.config['MAIL_DEFAULT_SENDER'] = "pholaguna25@gmail.com"
mail = Mail(app)

# ---------------------- Upload Folder ----------------------
UPLOAD_FOLDER = "uploads"
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# ---------------------- File Upload Helper ----------------------
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ---------------------- User Class ----------------------
from flask_login import UserMixin

class User(UserMixin):
    def __init__(self, id, email, role, first_name=None, last_name=None, rhu_id=None, lgu_id=None, hospital_id=None, profile_picture=None):
        self.id = id
        self.email = email
        self.role = role
        self.first_name = first_name
        self.last_name = last_name
        # support both legacy lgu_id and current rhu_id links
        self.db_rhu_id = rhu_id
        self.lgu_id = lgu_id
        self.rhu_id = rhu_id if rhu_id is not None else lgu_id
        self.hospital_id = hospital_id
        self.profile_picture = profile_picture

    @property
    def full_name(self):
        first = (self.first_name or "").strip() if isinstance(self.first_name, str) else (self.first_name or "")
        last = (self.last_name or "").strip() if isinstance(self.last_name, str) else (self.last_name or "")
        return (f"{first} {last}").strip()

    @property
    def username(self):
        """Display name used by templates.

        Many templates expect `current_user.username`. The database stores user identity
        as first/last name and email, so derive a stable, non-empty display name.
        """
        name = self.full_name
        if name:
            return name
        email = getattr(self, "email", None)
        if isinstance(email, str) and email.strip():
            return email.strip()
        return "User"


# ---------------------- User Loader ----------------------
@login_manager.user_loader
def load_user(user_id):
    cur = mysql.connection.cursor()
    user = None
    try:
        # Preferred schema: users has both rhu_id and legacy lgu_id.
        cur.execute("""
            SELECT id, email, role, first_name, last_name, rhu_id, lgu_id, hospital_id, profile_picture
            FROM users WHERE id=%s
        """, (user_id,))
        row = cur.fetchone()
        if row:
            user = {
                'id': row[0],
                'email': row[1],
                'role': row[2],
                'first_name': row[3],
                'last_name': row[4],
                'rhu_id': row[5],
                'lgu_id': row[6],
                'hospital_id': row[7],
                'profile_picture': row[8],
            }
    except Exception:
        # Fallback schema: users has no lgu_id column.
        cur.execute("""
            SELECT id, email, role, first_name, last_name, rhu_id, hospital_id, profile_picture
            FROM users WHERE id=%s
        """, (user_id,))
        row = cur.fetchone()
        if row:
            user = {
                'id': row[0],
                'email': row[1],
                'role': row[2],
                'first_name': row[3],
                'last_name': row[4],
                'rhu_id': row[5],
                'lgu_id': None,
                'hospital_id': row[6],
                'profile_picture': row[7],
            }
    cur.close()

    if user:
        return User(
            id=user['id'],
            email=user['email'],
            role=user['role'],
            first_name=user['first_name'],
            last_name=user['last_name'],
            rhu_id=user['rhu_id'],
            lgu_id=user['lgu_id'],
            hospital_id=user['hospital_id'],
            profile_picture=user['profile_picture']
        )
    return None

# ---------------------- Index ----------------------
@app.route('/')
def index():
    return redirect(url_for('login'))

# ---------------------- Login ----------------------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password_candidate = request.form['password']

        cur = mysql.connection.cursor()
        user = None
        try:
            cur.execute("""
                SELECT id, email, password, role, first_name, last_name, rhu_id, lgu_id, hospital_id
                FROM users WHERE email=%s
            """, (email,))
            row = cur.fetchone()
            if row:
                user = {
                    'id': row[0],
                    'email': row[1],
                    'password': row[2],
                    'role': row[3],
                    'first_name': row[4],
                    'last_name': row[5],
                    'rhu_id': row[6],
                    'lgu_id': row[7],
                    'hospital_id': row[8],
                }
        except Exception:
            cur.execute("""
                SELECT id, email, password, role, first_name, last_name, rhu_id, hospital_id
                FROM users WHERE email=%s
            """, (email,))
            row = cur.fetchone()
            if row:
                user = {
                    'id': row[0],
                    'email': row[1],
                    'password': row[2],
                    'role': row[3],
                    'first_name': row[4],
                    'last_name': row[5],
                    'rhu_id': row[6],
                    'lgu_id': None,
                    'hospital_id': row[7],
                }
        cur.close()

        if user and bcrypt.check_password_hash(user['password'], password_candidate):
            # create User - note: db select order differs in other places; keep current behaviour
            user_obj = User(
                user['id'],
                user['email'],
                user['role'],
                user['first_name'],
                user['last_name'],
                user['rhu_id'],
                user['lgu_id'],
                user['hospital_id']
            )
            login_user(user_obj)

            if user['role'] == "admin":
                return redirect(url_for('admin_dashboard'))
            elif user['role'] == "rhu" and user['rhu_id']:
                return redirect(url_for('rhu_dashboard', rhu_id=user['id']))
            elif user['role'] == "driver":
                return redirect(url_for('driver_dashboard'))
            elif user['role'] == "hospital" and user['hospital_id']:
                return redirect(url_for('hospital_dashboard', hospital_id=user['hospital_id']))
            else:
                flash("❌ Missing organization link (RHU/Hospital).", "danger")
                return redirect(url_for('login'))
        else:
            flash("❌ Invalid email or password", "danger")

    auth_step = (request.args.get('step') or '').strip() or None
    auth_email = (request.args.get('email') or '').strip() or None
    open_login_modal = (request.args.get('open') or '').strip().lower() in ('1', 'true', 'yes')
    if auth_step in ('forgot', 'otp', 'reset'):
        open_login_modal = True

    return render_template(
        "login.html",
        auth_step=auth_step,
        auth_email=auth_email,
        open_login_modal=open_login_modal,
    )

# ---------------------- Logout ----------------------
@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash("You have logged out", "info")
    return redirect(url_for('login'))

# ---------------------- Admin Dashboard ----------------------
@app.route('/admin/dashboard')
@login_required
def admin_dashboard():
    if current_user.role != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # User totals (same basis as user management: active accounts only)
        cur.execute("SELECT COUNT(*) AS total FROM users WHERE is_active = 1")
        total_users = int((cur.fetchone() or {}).get('total', 0) or 0)

        cur.execute("SELECT COUNT(*) AS total FROM users WHERE role = 'admin' AND is_active = 1")
        admin_count = int((cur.fetchone() or {}).get('total', 0) or 0)

        cur.execute("SELECT COUNT(*) AS total FROM users WHERE role = 'rhu' AND is_active = 1")
        rhu_count = int((cur.fetchone() or {}).get('total', 0) or 0)

        cur.execute("SELECT COUNT(*) AS total FROM users WHERE role = 'driver' AND is_active = 1")
        driver_count = int((cur.fetchone() or {}).get('total', 0) or 0)

        cur.execute("SELECT COUNT(*) AS total FROM users WHERE role = 'hospital' AND is_active = 1")
        hospital_count = int((cur.fetchone() or {}).get('total', 0) or 0)

        # Organization totals
        cur.execute("SELECT COUNT(*) AS total FROM hospital_list")
        total_hospitals = int((cur.fetchone() or {}).get('total', 0) or 0)

        cur.execute("SELECT COUNT(*) AS total FROM rhu_list")
        total_rhus = int((cur.fetchone() or {}).get('total', 0) or 0)

        # Recent activity (lightweight feed)
        recent_activities = []
        cur.execute("""
            SELECT first_name, last_name, role, created_at
            FROM users
            WHERE is_active = 1
            ORDER BY created_at DESC
            LIMIT 8
        """)
        for row in (cur.fetchall() or []):
            role = (row.get('role') or '').strip().lower()
            role_label = role.upper() if role else 'USER'
            full_name = f"{row.get('first_name') or ''} {row.get('last_name') or ''}".strip() or 'User'
            created_at = row.get('created_at')
            ts = created_at.strftime('%Y-%m-%d %H:%M') if created_at else 'Recently'

            recent_activities.append({
                'type': 'user',
                'icon': 'user-plus',
                'message': f"{role_label} account created: {full_name}",
                'timestamp': ts,
            })

        # Admin notifications (optional, safe fallback)
        notifications = []
        notification_count = 0
        try:
            _ensure_notifications_table(cur)
            cur.execute("""
                SELECT type, title, message, created_at
                FROM notifications
                WHERE user_id = %s AND is_read = FALSE
                ORDER BY created_at DESC
                LIMIT 5
            """, (current_user.id,))
            raw_notifications = cur.fetchall() or []

            for n in raw_notifications:
                notif_type = (n.get('type') or 'info').strip().lower()
                icon = 'info-circle'
                if notif_type in ('warning', 'failed', 'rejected'):
                    icon = 'triangle-exclamation'
                elif notif_type in ('success', 'accepted', 'assigned'):
                    icon = 'circle-check'

                created_at = n.get('created_at')
                ts = created_at.strftime('%Y-%m-%d %H:%M') if created_at else 'Just now'

                notifications.append({
                    'type': notif_type,
                    'title': n.get('title') or 'System Notification',
                    'message': n.get('message') or '',
                    'icon': icon,
                    'time': ts,
                })

            notification_count = len(raw_notifications)
        except Exception:
            notifications = []
            notification_count = 0

        # Basic system status placeholders
        last_backup = 'N/A'
        system_uptime = 'N/A'
        active_sessions = '0'

    finally:
        cur.close()

    return render_template(
        "admin_dashboard.html",
        total_users=total_users,
        admin_count=admin_count,
        rhu_count=rhu_count,
        driver_count=driver_count,
        hospital_count=hospital_count,
        total_hospitals=total_hospitals,
        total_rhus=total_rhus,
        recent_activities=recent_activities,
        notifications=notifications,
        notification_count=notification_count,
        last_backup=last_backup,
        system_uptime=system_uptime,
        active_sessions=active_sessions,
    )


@app.route('/admin/settings')
@login_required
def admin_settings():
    if current_user.role != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for('login'))

    return render_template('admin_settings.html')


@app.route('/admin/update-profile', methods=['POST'])
@login_required
def update_admin_profile():
    if current_user.role != "admin":
        return jsonify({'success': False, 'message': 'Unauthorized access.'}), 403

    data = request.get_json(silent=True) or {}
    first_name = (data.get('firstName') or '').strip()
    last_name = (data.get('lastName') or '').strip()
    email = (data.get('email') or '').strip()

    if not first_name or not last_name or not email:
        return jsonify({'success': False, 'message': 'All fields are required.'}), 400

    cur = mysql.connection.cursor()
    try:
        cur.execute(
            "UPDATE users SET first_name=%s, last_name=%s, email=%s WHERE id=%s",
            (first_name, last_name, email, current_user.id)
        )
        mysql.connection.commit()
        return jsonify({'success': True})
    except Exception as e:
        mysql.connection.rollback()
        app.logger.exception('Error updating admin profile')
        return jsonify({'success': False, 'message': 'Database error occurred.'}), 500
    finally:
        cur.close()


@app.route('/admin/update-profile-picture', methods=['POST'])
@login_required
def update_admin_profile_picture():
    if current_user.role != "admin":
        return jsonify({'success': False, 'message': 'Unauthorized access.'}), 403

    remove_profile_picture = False
    uploaded_file = None

    if request.is_json:
        data = request.get_json(silent=True) or {}
        remove_profile_picture = bool(data.get('removeProfilePicture'))
    else:
        uploaded_file = request.files.get('profile_picture')
        remove_profile_picture = request.form.get('removeProfilePicture') == 'true'

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT profile_picture FROM users WHERE id=%s", (current_user.id,))
        user_row = cur.fetchone() or {}
        current_picture = user_row.get('profile_picture')
        cur.close()

        if remove_profile_picture:
            if current_picture and isinstance(current_picture, str) and current_picture.startswith('/uploads/'):
                old_path = current_picture.lstrip('/')
                if os.path.exists(old_path):
                    try:
                        os.remove(old_path)
                    except Exception:
                        pass

            cur = mysql.connection.cursor()
            cur.execute('UPDATE users SET profile_picture=%s WHERE id=%s', (None, current_user.id))
            mysql.connection.commit()
            return jsonify({'success': True, 'profile_picture_url': None})

        if not uploaded_file or not uploaded_file.filename:
            return jsonify({'success': False, 'message': 'Please select an image file.'}), 400

        if not uploaded_file.filename.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
            return jsonify({'success': False, 'message': 'Unsupported image format.'}), 400

        profile_picture_folder = os.path.join(app.config['UPLOAD_FOLDER'], 'profile_pictures')
        os.makedirs(profile_picture_folder, exist_ok=True)

        filename = secure_filename(uploaded_file.filename)
        unique_filename = f"admin_{current_user.id}_{int(time.time())}_{secrets.token_hex(6)}_{filename}"
        file_path = os.path.join(profile_picture_folder, unique_filename)
        uploaded_file.save(file_path)

        if current_picture and isinstance(current_picture, str) and current_picture.startswith('/uploads/'):
            old_path = current_picture.lstrip('/')
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except Exception:
                    pass

        profile_picture_url = url_for('uploaded_file', filename=f'profile_pictures/{unique_filename}')
        cur = mysql.connection.cursor()
        cur.execute('UPDATE users SET profile_picture=%s WHERE id=%s', (profile_picture_url, current_user.id))
        mysql.connection.commit()
        return jsonify({'success': True, 'profile_picture_url': profile_picture_url})
    except Exception:
        mysql.connection.rollback()
        app.logger.exception('Error updating admin profile picture')
        return jsonify({'success': False, 'message': 'Database error occurred.'}), 500
    finally:
        try:
            cur.close()
        except Exception:
            pass


@app.route('/admin/update-password', methods=['POST'])
@login_required
def update_admin_password():
    if current_user.role != "admin":
        return jsonify({'success': False, 'message': 'Unauthorized access.'}), 403

    data = request.get_json(silent=True) or {}
    current_password = (data.get('currentPassword') or '').strip()
    new_password = (data.get('newPassword') or '').strip()

    if not current_password or not new_password:
        return jsonify({'success': False, 'message': 'Please fill in all password fields.'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute('SELECT password FROM users WHERE id=%s', (current_user.id,))
        user = cur.fetchone() or {}
        if not user or not bcrypt.check_password_hash(user['password'], current_password):
            return jsonify({'success': False, 'message': 'Current password is incorrect.'}), 400

        hashed_pw = bcrypt.generate_password_hash(new_password).decode('utf-8')
        cur.close()
        cur = mysql.connection.cursor()
        cur.execute('UPDATE users SET password=%s WHERE id=%s', (hashed_pw, current_user.id))
        mysql.connection.commit()
        return jsonify({'success': True})
    except Exception:
        mysql.connection.rollback()
        app.logger.exception('Error updating admin password')
        return jsonify({'success': False, 'message': 'Database error occurred.'}), 500
    finally:
        try:
            cur.close()
        except Exception:
            pass

# ---------------------- Admin Hospitals ----------------------
@app.route('/admin/hospitals')
@login_required
def admin_hospitals():
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("SELECT id, name FROM hospital_list ORDER BY name")
    hospitals = cur.fetchall()
    cur.execute("SELECT id, name FROM rhu_list ORDER BY name")
    rhu_list = cur.fetchall()
    cur.close()
    return render_template('admin_hospital.html', hospitals=hospitals, rhu_list=rhu_list)


@app.route('/admin/hospitals/add', methods=['POST'])
@login_required
def admin_add_hospital():
    if current_user.role != "admin":
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    hospital_name = (request.form.get('name') or '').strip()
    latitude_raw = (request.form.get('latitude') or '').strip()
    longitude_raw = (request.form.get('longitude') or '').strip()

    if len(hospital_name) < 2:
        return jsonify({'success': False, 'message': 'Hospital name must be at least 2 characters.'}), 400

    if not latitude_raw or not longitude_raw:
        return jsonify({'success': False, 'message': 'Latitude and longitude are required.'}), 400

    try:
        latitude = float(latitude_raw)
        longitude = float(longitude_raw)
    except Exception:
        return jsonify({'success': False, 'message': 'Latitude/longitude must be valid numbers.'}), 400

    if latitude < -90 or latitude > 90:
        return jsonify({'success': False, 'message': 'Latitude must be between -90 and 90.'}), 400

    if longitude < -180 or longitude > 180:
        return jsonify({'success': False, 'message': 'Longitude must be between -180 and 180.'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT id FROM hospital_list WHERE LOWER(name) = LOWER(%s) LIMIT 1", (hospital_name,))
        existing = cur.fetchone()
        if existing:
            return jsonify({'success': False, 'message': 'Hospital already exists.'}), 409

        cur.execute(
            "INSERT INTO hospital_list (name, latitude, longitude) VALUES (%s, %s, %s)",
            (hospital_name, latitude, longitude)
        )
        hospital_id = cur.lastrowid

        # Initialize empty capacity so bed views work immediately for new hospitals.
        cur.execute("""
            INSERT INTO hospital_capacity (
                hospital_id,
                emergency_beds,
                emergency_occupied,
                icu_beds,
                icu_occupied,
                ward_beds,
                ward_occupied,
                total_beds,
                occupied_beds,
                available_beds,
                last_updated
            ) VALUES (%s, 0, 0, 0, 0, 0, 0, 0, 0, 0, NOW())
        """, (hospital_id,))

        mysql.connection.commit()
        return jsonify({
            'success': True,
            'message': 'Hospital added successfully.',
            'hospital': {
                'id': hospital_id,
                'name': hospital_name,
                'latitude': latitude,
                'longitude': longitude,
            }
        }), 201
    except Exception:
        mysql.connection.rollback()
        app.logger.exception("Failed to add hospital from admin_hospitals")
        return jsonify({'success': False, 'message': 'Unable to add hospital right now.'}), 500
    finally:
        cur.close()


# ---------------------- Admin Edit Referral (Modal) ----------------------
@app.route('/admin/edit_referral', methods=['POST'])
@login_required
def admin_edit_referral():
    """Handles the Edit Referral modal in templates/admin_hospital.html."""
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    referral_id = (request.form.get('referral_id') or '').strip()
    hospital_id = (request.form.get('hospital_id') or '').strip()
    priority_level = (request.form.get('priority_level') or '').strip()
    status = (request.form.get('status') or '').strip()
    bed_type = (request.form.get('bed_type') or '').strip()
    diagnosis = (request.form.get('diagnosis') or '').strip()
    clinical_notes = (request.form.get('clinical_notes') or '').strip()

    if not referral_id:
        flash("Missing referral id.", "danger")
        return redirect(request.referrer or url_for('admin_hospitals'))

    try:
        referral_id_int = int(referral_id)
    except Exception:
        flash("Invalid referral id.", "danger")
        return redirect(request.referrer or url_for('admin_hospitals'))

    hospital_id_int = None
    if hospital_id:
        try:
            hospital_id_int = int(hospital_id)
        except Exception:
            hospital_id_int = None

    # Best-effort parse: "chief / primary" -> chief_complaint + primary_diagnosis
    chief_complaint = diagnosis
    primary_diagnosis = None
    if ' / ' in diagnosis:
        parts = diagnosis.split(' / ', 1)
        chief_complaint = (parts[0] or '').strip()
        primary_diagnosis = (parts[1] or '').strip() or None

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Ensure referral exists
        cur.execute("SELECT id FROM referrals WHERE id=%s", (referral_id_int,))
        if not cur.fetchone():
            flash("Referral not found.", "danger")
            return redirect(request.referrer or url_for('admin_hospitals'))

        set_clauses = []
        params = []

        if priority_level:
            set_clauses.append("priority_level=%s")
            params.append(priority_level.strip().lower())

        if status:
            set_clauses.append("status=%s")
            params.append(status.strip().lower())

        # bed_type: allow empty -> NULL
        if bed_type == '':
            set_clauses.append("bed_type=NULL")
        else:
            set_clauses.append("bed_type=%s")
            params.append(bed_type.strip().lower())

        if chief_complaint is not None:
            set_clauses.append("chief_complaint=%s")
            params.append(chief_complaint)

        if primary_diagnosis is not None:
            set_clauses.append("primary_diagnosis=%s")
            params.append(primary_diagnosis)

        # clinical notes: prefer additional_notes, fallback to clinical_notes if schema differs
        if clinical_notes != '':
            try:
                cur.execute(
                    "UPDATE referrals SET additional_notes=%s, last_updated=NOW() WHERE id=%s",
                    (clinical_notes, referral_id_int)
                )
            except Exception:
                try:
                    cur.execute(
                        "UPDATE referrals SET clinical_notes=%s, last_updated=NOW() WHERE id=%s",
                        (clinical_notes, referral_id_int)
                    )
                except Exception:
                    # If neither column exists, ignore notes update
                    pass

        if set_clauses:
            params.append(referral_id_int)
            cur.execute(
                f"UPDATE referrals SET {', '.join(set_clauses)}, last_updated=NOW() WHERE id=%s",
                tuple(params)
            )

        # Best-effort: reflect status/bed_type into hospital_incoming_referrals to move between tabs.
        if hospital_id_int is not None and status:
            s = status.strip().lower()
            if s == 'returned':
                # Match return flow: remove incoming record (referral remains returned in referrals table)
                try:
                    cur.execute(
                        "DELETE FROM hospital_incoming_referrals WHERE referral_id=%s AND hospital_id=%s",
                        (referral_id_int, hospital_id_int)
                    )
                except Exception:
                    pass
            else:
                # Update bed_type (if column exists)
                try:
                    if bed_type == '':
                        cur.execute(
                            "UPDATE hospital_incoming_referrals SET bed_type=NULL WHERE referral_id=%s AND hospital_id=%s",
                            (referral_id_int, hospital_id_int)
                        )
                    else:
                        cur.execute(
                            "UPDATE hospital_incoming_referrals SET bed_type=%s WHERE referral_id=%s AND hospital_id=%s",
                            (bed_type.strip().lower(), referral_id_int, hospital_id_int)
                        )
                except Exception:
                    pass

                # Update timeline columns to match selected status (only if those columns exist).
                try:
                    if s == 'pending':
                        cur.execute(
                            """
                            UPDATE hospital_incoming_referrals
                            SET accepted_at=NULL, admitted_at=NULL, discharged_at=NULL, rejected_at=NULL
                            WHERE referral_id=%s AND hospital_id=%s
                            """,
                            (referral_id_int, hospital_id_int)
                        )
                    elif s == 'accepted':
                        cur.execute(
                            """
                            UPDATE hospital_incoming_referrals
                            SET accepted_at=COALESCE(accepted_at, NOW()), admitted_at=NULL, discharged_at=NULL, rejected_at=NULL
                            WHERE referral_id=%s AND hospital_id=%s
                            """,
                            (referral_id_int, hospital_id_int)
                        )
                    elif s == 'admitted':
                        cur.execute(
                            """
                            UPDATE hospital_incoming_referrals
                            SET accepted_at=COALESCE(accepted_at, NOW()), admitted_at=COALESCE(admitted_at, NOW()), discharged_at=NULL, rejected_at=NULL
                            WHERE referral_id=%s AND hospital_id=%s
                            """,
                            (referral_id_int, hospital_id_int)
                        )
                    elif s == 'discharged':
                        cur.execute(
                            """
                            UPDATE hospital_incoming_referrals
                            SET accepted_at=COALESCE(accepted_at, NOW()), admitted_at=COALESCE(admitted_at, NOW()), discharged_at=COALESCE(discharged_at, NOW()), rejected_at=NULL
                            WHERE referral_id=%s AND hospital_id=%s
                            """,
                            (referral_id_int, hospital_id_int)
                        )
                except Exception:
                    # If some columns don't exist, keep backward-compatible behavior.
                    pass

        mysql.connection.commit()
        flash("Referral updated successfully.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error updating referral: {str(e)}", "danger")
    finally:
        cur.close()

    return redirect(request.referrer or url_for('admin_hospitals'))

# ---------------------- Admin Reports ----------------------
@app.route('/admin/reports')
@login_required
def admin_reports():
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Default stats/summary/reports so template rendering never fails
    stats = {'total_reports': 0, 'hospital_reports': 0, 'rhu_reports': 0, 'total_beds': 0, 'total_users': 0}
    summary = {'total_hospitals': 0, 'total_rhus': 0, 'total_staff': 0, 'total_users': 0, 'active_facilities': 0}
    reports = []
    users_summary = []

    # Try to populate summary stats
    try:
        cur.execute("SELECT COUNT(*) AS total FROM hospital_list")
        r = cur.fetchone()
        summary['total_hospitals'] = r['total'] if r and isinstance(r, dict) else (r[0] if r else 0)

        cur.execute("SELECT COUNT(*) AS total FROM rhu_list")
        r = cur.fetchone()
        summary['total_rhus'] = r['total'] if r and isinstance(r, dict) else (r[0] if r else 0)

        cur.execute("SELECT COUNT(*) AS total FROM users WHERE is_active=1")
        r = cur.fetchone()
        summary['total_staff'] = r['total'] if r and isinstance(r, dict) else (r[0] if r else 0)
        summary['total_users'] = summary['total_staff']
        stats['total_users'] = summary['total_users']

        summary['active_facilities'] = summary['total_hospitals'] + summary['total_rhus']

        cur.execute("SELECT SUM(total_beds) AS total FROM hospital_capacity")
        r = cur.fetchone()
        stats['total_beds'] = int(r['total']) if r and r.get('total') else 0
    except Exception:
        pass

    # Try to populate reports and counts if a reports table exists
    try:
        cur.execute("SELECT id, name, type, status, generated_date, generated_by, `format`, record_count FROM reports ORDER BY generated_date DESC LIMIT 50")
        reports = cur.fetchall()

        cur.execute("SELECT COUNT(*) AS total FROM reports")
        r = cur.fetchone()
        stats['total_reports'] = r['total'] if r and isinstance(r, dict) else (r[0] if r else 0)

        cur.execute("SELECT COUNT(*) AS total FROM reports WHERE type='hospital'")
        r = cur.fetchone()
        stats['hospital_reports'] = r['total'] if r and isinstance(r, dict) else (r[0] if r else 0)

        cur.execute("SELECT COUNT(*) AS total FROM reports WHERE type='rhu'")
        r = cur.fetchone()
        stats['rhu_reports'] = r['total'] if r and isinstance(r, dict) else (r[0] if r else 0)
    except Exception:
        # Ignore and leave defaults
        pass

    # Aggregate RHU-level referral statistics for the Reports page
    try:
        cur.execute("""
            SELECT r.id, r.name, r.latitude, r.longitude,
                   COUNT(ref.id) AS total_referrals,
                   SUM(CASE WHEN LOWER(TRIM(ref.status)) IN ('active','assigned') THEN 1 ELSE 0 END) AS active_referrals,
                   SUM(CASE WHEN LOWER(TRIM(ref.status)) = 'discharged' THEN 1 ELSE 0 END) AS discharged_referrals,
                   MAX(ref.created_at) AS last_referral_at
            FROM rhu_list r
            LEFT JOIN referrals ref ON ref.rhu_id = r.id
            GROUP BY r.id
            ORDER BY total_referrals DESC, r.name
        """)
        rhu_summary = cur.fetchall()
        # Normalize location and provide safe defaults
        for rr in rhu_summary:
            lat = rr.get('latitude') if isinstance(rr, dict) else None
            lon = rr.get('longitude') if isinstance(rr, dict) else None
            rr['location'] = f"{lat}, {lon}" if lat is not None and lon is not None else None
            rr['total_referrals'] = int(rr['total_referrals']) if rr and 'total_referrals' in rr and rr['total_referrals'] is not None else 0
            rr['active_referrals'] = int(rr['active_referrals']) if rr and 'active_referrals' in rr and rr['active_referrals'] is not None else 0
            rr['discharged_referrals'] = int(rr['discharged_referrals']) if rr and 'discharged_referrals' in rr and rr['discharged_referrals'] is not None else 0
    except Exception:
        rhu_summary = []

    # Aggregate Hospital-level referral statistics for the Reports page
    try:
        cur.execute("""
            SELECT h.id, h.name, h.latitude, h.longitude,
                   COUNT(hir.referral_id) AS total_referrals,
                   SUM(CASE WHEN hir.accepted_at IS NULL AND hir.rejected_at IS NULL AND hir.admitted_at IS NULL THEN 1 ELSE 0 END) AS incoming_referrals,
                   SUM(CASE WHEN hir.admitted_at IS NOT NULL AND hir.discharged_at IS NULL THEN 1 ELSE 0 END) AS admitted_referrals,
                   SUM(CASE WHEN hir.discharged_at IS NOT NULL THEN 1 ELSE 0 END) AS discharged_referrals,
                   MAX(hir.assigned_at) AS last_referral_at
            FROM hospital_list h
            LEFT JOIN hospital_incoming_referrals hir ON hir.hospital_id = h.id
            GROUP BY h.id
            ORDER BY total_referrals DESC, h.name
        """)
        hospital_summary = cur.fetchall()
        # Normalize location and provide safe defaults
        for hs in hospital_summary:
            lat = hs.get('latitude') if isinstance(hs, dict) else None
            lon = hs.get('longitude') if isinstance(hs, dict) else None
            hs['location'] = f"{lat}, {lon}" if lat is not None and lon is not None else None
            hs['total_referrals'] = int(hs['total_referrals']) if hs and 'total_referrals' in hs and hs['total_referrals'] is not None else 0
            hs['incoming_referrals'] = int(hs['incoming_referrals']) if hs and 'incoming_referrals' in hs and hs['incoming_referrals'] is not None else 0
            hs['admitted_referrals'] = int(hs['admitted_referrals']) if hs and 'admitted_referrals' in hs and hs['admitted_referrals'] is not None else 0
            hs['discharged_referrals'] = int(hs['discharged_referrals']) if hs and 'discharged_referrals' in hs and hs['discharged_referrals'] is not None else 0
    except Exception:
        hospital_summary = []

    # Active user list for the report page
    try:
        cur.execute("""
            SELECT u.id, u.first_name, u.last_name, u.email, u.role,
                   u.is_active, u.created_at,
                   r.name AS rhu_name,
                   h.name AS hospital_name
            FROM users u
            LEFT JOIN rhu_list r ON u.rhu_id = r.id
            LEFT JOIN hospital_list h ON u.hospital_id = h.id
            WHERE u.is_active = 1
            ORDER BY u.role ASC, u.id DESC
        """)
        users_summary = cur.fetchall()
        for user in users_summary:
            user['full_name'] = f"{user.get('first_name') or ''} {user.get('last_name') or ''}".strip() or 'User'
            created_at = user.get('created_at')
            user['created_at_display'] = created_at.strftime('%Y-%m-%d %H:%M') if created_at else 'N/A'
            user['facility'] = user.get('hospital_name') or user.get('rhu_name') or 'N/A'
    except Exception:
        users_summary = []

    cur.close()

    return render_template('admin_report.html',
                           stats=stats,
                           summary=summary,
                           reports=reports,
                           rhu_summary=rhu_summary,
                           hospital_summary=hospital_summary,
                           users_summary=users_summary)


def _ensure_notifications_table(cur):
    """Ensure the shared notifications table exists with required columns.

    This table is used for admin + hospital user notifications.
    """
    cur.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            referral_id INT NULL,
            type VARCHAR(50) DEFAULT 'info',
            title VARCHAR(255) NULL,
            message TEXT NULL,
            is_read BOOLEAN DEFAULT FALSE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            read_at DATETIME NULL
        )
    """)
    # Best-effort schema upgrades for older deployments
    for alter in (
        "ALTER TABLE notifications ADD COLUMN referral_id INT NULL",
        "ALTER TABLE notifications ADD COLUMN type VARCHAR(50) DEFAULT 'info'",
        "ALTER TABLE notifications ADD COLUMN title VARCHAR(255) NULL",
        "ALTER TABLE notifications ADD COLUMN message TEXT NULL",
        "ALTER TABLE notifications ADD COLUMN is_read BOOLEAN DEFAULT FALSE",
        "ALTER TABLE notifications ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP",
        "ALTER TABLE notifications ADD COLUMN read_at DATETIME NULL",
    ):
        try:
            cur.execute(alter)
        except Exception:
            pass


def _ensure_rhu_notifications_table(cur):
    """Ensure the RHU notifications table exists with required columns."""
    cur.execute("""
        CREATE TABLE IF NOT EXISTS rhu_notifications (
            id INT AUTO_INCREMENT PRIMARY KEY,
            user_id INT NOT NULL,
            referral_id INT NOT NULL,
            type VARCHAR(50) DEFAULT 'info',
            message TEXT,
            is_read BOOLEAN DEFAULT FALSE,
            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
            read_at DATETIME NULL
        )
    """)
    # Best-effort schema upgrades
    for alter in (
        "ALTER TABLE rhu_notifications ADD COLUMN type VARCHAR(50) DEFAULT 'info'",
        "ALTER TABLE rhu_notifications ADD COLUMN message TEXT",
        "ALTER TABLE rhu_notifications ADD COLUMN is_read BOOLEAN DEFAULT FALSE",
        "ALTER TABLE rhu_notifications ADD COLUMN created_at DATETIME DEFAULT CURRENT_TIMESTAMP",
        "ALTER TABLE rhu_notifications ADD COLUMN read_at DATETIME NULL",
    ):
        try:
            cur.execute(alter)
        except Exception:
            pass


def _notify_hospital_users(cur, hospital_id, referral_id, title, message, notif_type='info'):
    """Create a notification for all hospital users belonging to hospital_id."""
    if not hospital_id:
        return
    _ensure_notifications_table(cur)
    cur.execute(
        "SELECT id FROM users WHERE role='hospital' AND hospital_id=%s AND is_active=1",
        (hospital_id,)
    )
    recipients = cur.fetchall() or []
    for row in recipients:
        user_id = row['id'] if isinstance(row, dict) else row[0]
        cur.execute(
            """
            INSERT INTO notifications (user_id, referral_id, type, title, message, is_read)
            VALUES (%s, %s, %s, %s, %s, FALSE)
            """,
            (user_id, referral_id, notif_type, title, message)
        )


def _notify_rhu_users(cur, rhu_id, referral_id, message, notif_type='info'):
    """Create a notification for all RHU users belonging to rhu_id."""
    if not rhu_id:
        return
    _ensure_rhu_notifications_table(cur)
    cur.execute(
        "SELECT id FROM users WHERE role='rhu' AND rhu_id=%s AND is_active=1",
        (rhu_id,)
    )
    recipients = cur.fetchall() or []
    for row in recipients:
        user_id = row['id'] if isinstance(row, dict) else row[0]
        cur.execute(
            """
            INSERT INTO rhu_notifications (user_id, referral_id, type, message, is_read)
            VALUES (%s, %s, %s, %s, FALSE)
            """,
            (user_id, referral_id, notif_type, message)
        )


@app.route('/api/hospital/<int:hospital_id>/dashboard-data')
@login_required
def api_hospital_dashboard_data(hospital_id):
    """Live dashboard data for hospital dashboard (used by templates/hospital_dashboard.html)."""
    if current_user.role != 'hospital' or getattr(current_user, 'hospital_id', None) != hospital_id:
        return jsonify({'error': 'unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Capacity
        cur.execute("""
            SELECT total_beds, occupied_beds, available_beds,
                   emergency_beds, emergency_occupied,
                   icu_beds, icu_occupied,
                   ward_beds, ward_occupied,
                   ROUND((occupied_beds / total_beds) * 100, 0) AS percent
            FROM hospital_capacity
            WHERE hospital_id = %s
            ORDER BY last_updated DESC
            LIMIT 1
        """, (hospital_id,))
        cap_row = cur.fetchone()
        if cap_row:
            capacity = dict(cap_row)

            capacity['icu_total'] = capacity.get('icu_beds', 0) or 0
            capacity['icu_occupied'] = capacity.get('icu_occupied', 0) or 0
            capacity['icu_available'] = max(capacity['icu_total'] - capacity['icu_occupied'], 0)
            capacity['icu_percent'] = round((capacity['icu_occupied'] / capacity['icu_total']) * 100, 0) if capacity['icu_total'] > 0 else 0

            capacity['ward_total'] = capacity.get('ward_beds', 0) or 0
            capacity['ward_occupied'] = capacity.get('ward_occupied', 0) or 0
            capacity['ward_available'] = max(capacity['ward_total'] - capacity['ward_occupied'], 0)
            capacity['ward_percent'] = round((capacity['ward_occupied'] / capacity['ward_total']) * 100, 0) if capacity['ward_total'] > 0 else 0

            capacity['emergency_total'] = capacity.get('emergency_beds', 0) or 0
            capacity['emergency_occupied'] = capacity.get('emergency_occupied', 0) or 0
            capacity['emergency_available'] = max(capacity['emergency_total'] - capacity['emergency_occupied'], 0)
            capacity['emergency_percent'] = round((capacity['emergency_occupied'] / capacity['emergency_total']) * 100, 0) if capacity['emergency_total'] > 0 else 0

            capacity['er_total'] = capacity['emergency_total']
            capacity['er_occupied'] = capacity['emergency_occupied']
            capacity['er_available'] = capacity['emergency_available']
            capacity['er_percent'] = capacity['emergency_percent']
        else:
            capacity = {
                'total_beds': 0, 'occupied_beds': 0, 'available_beds': 0, 'percent': 0,
                'icu_total': 0, 'icu_occupied': 0, 'icu_available': 0, 'icu_percent': 0,
                'ward_total': 0, 'ward_occupied': 0, 'ward_available': 0, 'ward_percent': 0,
                'emergency_total': 0, 'emergency_occupied': 0, 'emergency_available': 0, 'emergency_percent': 0,
                'er_total': 0, 'er_occupied': 0, 'er_available': 0, 'er_percent': 0,
            }

        # Incoming stats
        cur.execute("""
            SELECT
              SUM(CASE WHEN hir.admitted_at IS NULL AND hir.rejected_at IS NULL AND hir.accepted_at IS NULL THEN 1 ELSE 0 END) AS incoming_count,
              SUM(CASE WHEN hir.accepted_at IS NOT NULL AND hir.admitted_at IS NULL THEN 1 ELSE 0 END) AS accepted_count,
              SUM(CASE WHEN hir.admitted_at IS NOT NULL AND hir.discharged_at IS NULL THEN 1 ELSE 0 END) AS admitted_count,
              SUM(CASE WHEN hir.discharged_at IS NOT NULL THEN 1 ELSE 0 END) AS discharged_count,
              SUM(CASE WHEN hir.rejected_at IS NOT NULL THEN 1 ELSE 0 END) AS rejected_count,
              COUNT(*) AS total_referrals
            FROM hospital_incoming_referrals hir
            WHERE hir.hospital_id = %s
        """, (hospital_id,))
        stats = cur.fetchone() or {}
        for k in ('incoming_count', 'accepted_count', 'admitted_count', 'discharged_count', 'rejected_count', 'total_referrals'):
            stats[k] = int(stats.get(k, 0) or 0)

        # My referrals overview
        cur.execute("""
            SELECT
              SUM(CASE WHEN LOWER(TRIM(status)) = 'pending' THEN 1 ELSE 0 END) AS pending,
              SUM(CASE WHEN LOWER(TRIM(status)) = 'assigned' THEN 1 ELSE 0 END) AS assigned,
              SUM(CASE WHEN LOWER(TRIM(status)) = 'successful' THEN 1 ELSE 0 END) AS successful,
              SUM(CASE WHEN LOWER(TRIM(status)) = 'failed' THEN 1 ELSE 0 END) AS failed,
              SUM(CASE WHEN LOWER(TRIM(status)) = 'returned' THEN 1 ELSE 0 END) AS returned
            FROM referrals
            WHERE hospital_id = %s OR created_by = %s
        """, (hospital_id, current_user.id))
        my_referrals = cur.fetchone() or {}
        for k in ('pending', 'assigned', 'successful', 'failed', 'returned'):
            my_referrals[k] = int(my_referrals.get(k, 0) or 0)
        my_referrals['total'] = sum(my_referrals[k] for k in ('pending', 'assigned', 'successful', 'failed', 'returned'))

        return jsonify({'capacity': capacity, 'stats': stats, 'my_referrals': my_referrals})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/api/rhu/dashboard-data')
@login_required
def api_rhu_dashboard_data():
    """Live dashboard data for RHU dashboard (used by templates/rhu_dashboard.html)."""
    if current_user.role != 'rhu':
        return jsonify({'error': 'unauthorized'}), 403

    rhu_id = getattr(current_user, 'rhu_id', None)
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Counts by status for this RHU
        cur.execute("""
            SELECT
                            COALESCE(COUNT(*), 0) AS my_referrals_total,
                            COALESCE(SUM(CASE WHEN discharged_at IS NOT NULL THEN 1 ELSE 0 END), 0) AS discharged_count,
              SUM(CASE WHEN LOWER(TRIM(status)) IN ('active', 'pending') THEN 1 ELSE 0 END) AS active_count,
              SUM(CASE WHEN LOWER(TRIM(status)) = 'assigned' THEN 1 ELSE 0 END) AS assigned_count,
              SUM(CASE WHEN LOWER(TRIM(status)) IN ('successful','discharged') THEN 1 ELSE 0 END) AS successful_count,
              SUM(CASE WHEN LOWER(TRIM(status)) = 'failed' THEN 1 ELSE 0 END) AS failed_count,
              SUM(CASE WHEN LOWER(TRIM(status)) = 'returned' THEN 1 ELSE 0 END) AS returned_count
            FROM referrals
            WHERE rhu_id = %s
        """, (rhu_id,))
        counts = cur.fetchone() or {}
        for k in ('my_referrals_total', 'discharged_count', 'active_count', 'assigned_count', 'successful_count', 'failed_count', 'returned_count'):
            counts[k] = int(counts.get(k, 0) or 0)

        # Notifications for this user
        _ensure_rhu_notifications_table(cur)
        cur.execute("""
            SELECT id, referral_id, type, message, is_read, created_at
            FROM rhu_notifications
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT 50
        """, (current_user.id,))
        notifications = cur.fetchall() or []

        return jsonify({'counts': counts, 'notifications': notifications})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

@app.route('/admin/hospitals/<int:hospital_id>/incoming_json')
@login_required
def admin_hospital_incoming_json(hospital_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT patient_address FROM referrals LIMIT 1")
        patient_address_select = "r.patient_address, "
    except Exception:
        patient_address_select = "NULL AS patient_address, "

    try:
        cur.execute(f"""
             SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                 r.priority_level, r.created_at, {patient_address_select}r.patient_contact,
                 r.gender, r.age, r.history_illness, r.allergies, r.medications,
                 r.blood_pressure, r.heart_rate, r.temperature, r.respiratory_rate,
                 r.oxygen_saturation, r.height, r.weight, r.bmi, r.philhealth,
                 r.urgent_case, r.loc, r.skin, r.recommendation, r.setup_required,
                 r.additional_notes, r.birthdate, r.civil_status,
                 l.name AS rhu_name, ref_h.name AS hospital_name,
                 CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            LEFT JOIN rhu_list l ON r.rhu_id = l.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            WHERE hir.hospital_id = %s AND hir.admitted_at IS NULL AND hir.rejected_at IS NULL AND hir.accepted_at IS NULL
            ORDER BY hir.assigned_at DESC
        """, (hospital_id,))
    except Exception:
        cur.execute("""
            SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                   r.priority_level, r.created_at, NULL AS patient_address, NULL AS patient_contact,
                   NULL AS gender, NULL AS age, NULL AS history_illness, NULL AS allergies,
                   NULL AS medications, NULL AS blood_pressure, NULL AS heart_rate,
                   NULL AS temperature, NULL AS respiratory_rate, NULL AS oxygen_saturation,
                   NULL AS height, NULL AS weight, NULL AS bmi, NULL AS philhealth,
                   NULL AS urgent_case, NULL AS loc, NULL AS skin, NULL AS recommendation,
                   NULL AS setup_required, NULL AS additional_notes, NULL AS birthdate,
                   NULL AS civil_status, NULL AS rhu_name, NULL AS hospital_name,
                   CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            WHERE hir.hospital_id = %s AND hir.admitted_at IS NULL AND hir.rejected_at IS NULL AND hir.accepted_at IS NULL
            ORDER BY hir.assigned_at DESC
        """, (hospital_id,))

    incoming = cur.fetchall()
    cur.close()
    return jsonify({'incoming': incoming})

@app.route('/admin/hospitals/<int:hospital_id>/accepted_json')
@login_required
def admin_hospital_accepted_json(hospital_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT patient_address FROM referrals LIMIT 1")
        patient_address_select = "r.patient_address, "
    except Exception:
        patient_address_select = "NULL AS patient_address, "

    try:
        cur.execute(f"""
             SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                 r.priority_level, hir.accepted_at, {patient_address_select}r.patient_contact,
                 r.gender, r.age, r.history_illness, r.allergies, r.medications,
                 r.blood_pressure, r.heart_rate, r.temperature, r.respiratory_rate,
                 r.oxygen_saturation, r.height, r.weight, r.bmi, r.philhealth,
                 r.urgent_case, r.loc, r.skin, r.recommendation, r.setup_required,
                 r.additional_notes, r.birthdate, r.civil_status,
                 hir.driver_id, da.status AS driver_status,
                 l.name AS rhu_name, ref_h.name AS hospital_name,
                 CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            LEFT JOIN driver_assignments da ON hir.driver_id = da.driver_id AND da.referral_id = hir.referral_id
            LEFT JOIN rhu_list l ON r.rhu_id = l.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            WHERE hir.hospital_id = %s AND hir.accepted_at IS NOT NULL AND hir.admitted_at IS NULL AND hir.rejected_at IS NULL
            ORDER BY hir.accepted_at DESC
        """, (hospital_id,))
    except Exception:
        cur.execute("""
            SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                   r.priority_level, hir.accepted_at, NULL AS patient_address, NULL AS patient_contact,
                   NULL AS gender, NULL AS age, NULL AS history_illness, NULL AS allergies,
                   NULL AS medications, NULL AS blood_pressure, NULL AS heart_rate,
                   NULL AS temperature, NULL AS respiratory_rate, NULL AS oxygen_saturation,
                   NULL AS height, NULL AS weight, NULL AS bmi, NULL AS philhealth,
                   NULL AS urgent_case, NULL AS loc, NULL AS skin, NULL AS recommendation,
                   NULL AS setup_required, NULL AS additional_notes, NULL AS birthdate,
                   NULL AS civil_status, NULL AS driver_id, NULL AS driver_status,
                   NULL AS rhu_name, NULL AS hospital_name,
                   CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            WHERE hir.hospital_id = %s AND hir.accepted_at IS NOT NULL AND hir.admitted_at IS NULL AND hir.rejected_at IS NULL
            ORDER BY hir.accepted_at DESC
        """, (hospital_id,))

    accepted = cur.fetchall()
    cur.close()
    return jsonify({'accepted': accepted})

@app.route('/admin/hospitals/<int:hospital_id>/admitted_json')
@login_required
def admin_hospital_admitted_json(hospital_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT patient_address FROM referrals LIMIT 1")
        patient_address_select = "r.patient_address, "
    except Exception:
        patient_address_select = "NULL AS patient_address, "

    try:
        cur.execute("SELECT bed_type FROM hospital_incoming_referrals LIMIT 1")
        admitted_bed_type_select = "hir.bed_type AS admitted_bed_type, "
    except Exception:
        admitted_bed_type_select = "NULL AS admitted_bed_type, "

    try:
        cur.execute(f"""
             SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                 r.priority_level, hir.accepted_at, hir.admitted_at, {patient_address_select}
                 r.patient_contact, r.gender, r.age, r.history_illness, r.allergies,
                 r.medications, r.blood_pressure, r.heart_rate, r.temperature,
                 r.respiratory_rate, r.oxygen_saturation, r.height, r.weight, r.bmi,
                 r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
                 r.setup_required, r.additional_notes, r.birthdate, r.civil_status,
                 r.bed_type, {admitted_bed_type_select}
                 l.name AS rhu_name, ref_h.name AS hospital_name,
                 CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            LEFT JOIN rhu_list l ON r.rhu_id = l.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            WHERE hir.hospital_id = %s AND hir.admitted_at IS NOT NULL AND hir.discharged_at IS NULL
            ORDER BY hir.admitted_at DESC
        """, (hospital_id,))
    except Exception:
        cur.execute("""
            SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                   r.priority_level, hir.accepted_at, hir.admitted_at, NULL AS patient_address,
                   NULL AS patient_contact, NULL AS gender, NULL AS age, NULL AS history_illness,
                   NULL AS allergies, NULL AS medications, NULL AS blood_pressure,
                   NULL AS heart_rate, NULL AS temperature, NULL AS respiratory_rate,
                   NULL AS oxygen_saturation, NULL AS height, NULL AS weight, NULL AS bmi,
                   NULL AS philhealth, NULL AS urgent_case, NULL AS loc, NULL AS skin,
                   NULL AS recommendation, NULL AS setup_required, NULL AS additional_notes,
                   NULL AS birthdate, NULL AS civil_status, NULL AS bed_type,
                   NULL AS admitted_bed_type, NULL AS rhu_name, NULL AS hospital_name,
                   CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            WHERE hir.hospital_id = %s AND hir.admitted_at IS NOT NULL AND hir.discharged_at IS NULL
            ORDER BY hir.admitted_at DESC
        """, (hospital_id,))

    admitted = cur.fetchall()
    cur.close()
    return jsonify({'admitted': admitted})

@app.route('/admin/hospitals/<int:hospital_id>/all_referrals_json')
@login_required
def admin_hospital_all_referrals_json(hospital_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT patient_address FROM referrals LIMIT 1")
        patient_address_select = "r.patient_address, "
    except Exception:
        patient_address_select = "NULL AS patient_address, "

    try:
        cur.execute("SELECT bed_type FROM hospital_incoming_referrals LIMIT 1")
        admitted_bed_type_select = "hir.bed_type AS admitted_bed_type, "
    except Exception:
        admitted_bed_type_select = "NULL AS admitted_bed_type, "

    try:
        cur.execute(f"""
             SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                 r.priority_level, r.status, r.created_at, hir.accepted_at, hir.admitted_at,
                 hir.discharged_at, hir.rejected_at, {patient_address_select}r.patient_contact,
                 r.gender, r.age, r.history_illness, r.allergies, r.medications,
                 r.blood_pressure, r.heart_rate, r.temperature, r.respiratory_rate,
                 r.oxygen_saturation, r.height, r.weight, r.bmi, r.philhealth,
                 r.urgent_case, r.loc, r.skin, r.recommendation, r.setup_required,
                 r.additional_notes, r.birthdate, r.civil_status,
                 r.bed_type, {admitted_bed_type_select}
                 l.name AS rhu_name, ref_h.name AS hospital_name,
                 CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            LEFT JOIN rhu_list l ON r.rhu_id = l.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            WHERE hir.hospital_id = %s
            ORDER BY r.created_at DESC
        """, (hospital_id,))
    except Exception:
        cur.execute("""
            SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                   r.priority_level, r.status, r.created_at, hir.accepted_at, hir.admitted_at,
                   hir.discharged_at, hir.rejected_at, NULL AS patient_address,
                   NULL AS patient_contact, NULL AS gender, NULL AS age, NULL AS history_illness,
                   NULL AS allergies, NULL AS medications, NULL AS blood_pressure,
                   NULL AS heart_rate, NULL AS temperature, NULL AS respiratory_rate,
                   NULL AS oxygen_saturation, NULL AS height, NULL AS weight, NULL AS bmi,
                   NULL AS philhealth, NULL AS urgent_case, NULL AS loc, NULL AS skin,
                   NULL AS recommendation, NULL AS setup_required, NULL AS additional_notes,
                   NULL AS birthdate, NULL AS civil_status, NULL AS bed_type,
                   NULL AS admitted_bed_type, NULL AS rhu_name, NULL AS hospital_name,
                   CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            WHERE hir.hospital_id = %s
            ORDER BY r.created_at DESC
        """, (hospital_id,))

    all_refs = cur.fetchall()
    cur.close()
    return jsonify({'all': all_refs})

@app.route('/admin/hospitals/<int:hospital_id>/discharged_json')
@login_required
def admin_hospital_discharged_json(hospital_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT
                   hir.id,
                   hir.referral_id,
                   r.patient_name,
                   r.first_name,
                   r.middle_name,
                   r.surname,
                   r.suffix,
                   r.suffix_other,
                   r.chief_complaint,
                   r.primary_diagnosis,
                   r.priority_level,
                   r.bed_type,
                   r.admitted_at,
                   r.status,
                   r.rhu_id,
                   rl.rhu_name,
                   COALESCE(hir.discharge_method, r.discharge_method) AS discharge_method,
                   COALESCE(hir.discharged_at, r.discharged_at) AS discharged_at,
                   r.created_at,
                   CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN rhu_list rl ON r.rhu_id = rl.id
            WHERE hir.hospital_id = %s
              AND COALESCE(hir.discharged_at, r.discharged_at) IS NOT NULL
            ORDER BY COALESCE(hir.discharged_at, r.discharged_at) DESC
        """, (hospital_id,))
        discharged_refs = cur.fetchall()
        cur.close()
        return jsonify({'discharged': discharged_refs})

    except MySQLdb.OperationalError as e:
        # Fallback for schemas missing some referral columns.
        if not (e.args and e.args[0] == 1054):
            cur.close()
            app.logger.exception("OperationalError in discharged_json")
            return jsonify({'discharged': []})

        try:
            cur.execute("""
                SELECT
                       hir.id,
                       hir.referral_id,
                       r.patient_name,
                       r.chief_complaint,
                       r.priority_level,
                       r.status,
                       r.rhu_id,
                       rl.rhu_name,
                       NULL AS discharge_method,
                       hir.discharged_at,
                       CONCAT(u.first_name, ' ', u.last_name) AS referred_by
                FROM hospital_incoming_referrals hir
                JOIN referrals r ON hir.referral_id = r.id
                LEFT JOIN users u ON r.created_by = u.id
                LEFT JOIN rhu_list rl ON r.rhu_id = rl.id
                WHERE hir.hospital_id = %s AND hir.discharged_at IS NOT NULL
                ORDER BY hir.discharged_at DESC
            """, (hospital_id,))
            discharged_refs = cur.fetchall()
            cur.close()
            return jsonify({'discharged': discharged_refs})
        except MySQLdb.OperationalError as fallback_err:
            # Final fallback for legacy schemas without rhu_id / rhu_list.
            if not (fallback_err.args and fallback_err.args[0] == 1054):
                cur.close()
                app.logger.exception("OperationalError in discharged_json fallback")
                return jsonify({'discharged': []})

            cur.execute("""
                SELECT
                       hir.id,
                       hir.referral_id,
                       r.patient_name,
                       r.chief_complaint,
                       r.priority_level,
                       r.status,
                       NULL AS rhu_id,
                       NULL AS rhu_name,
                       NULL AS discharge_method,
                       hir.discharged_at,
                       CONCAT(u.first_name, ' ', u.last_name) AS referred_by
                FROM hospital_incoming_referrals hir
                JOIN referrals r ON hir.referral_id = r.id
                LEFT JOIN users u ON r.created_by = u.id
                WHERE hir.hospital_id = %s AND hir.discharged_at IS NOT NULL
                ORDER BY hir.discharged_at DESC
            """, (hospital_id,))
            discharged_refs = cur.fetchall()
            cur.close()
            return jsonify({'discharged': discharged_refs})
    except Exception:
        cur.close()
        app.logger.exception("Unhandled error in discharged_json")
        return jsonify({'discharged': []})

@app.route('/admin/hospitals/<int:hospital_id>/beds_json')
@login_required
def admin_hospital_beds_json(hospital_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT id, emergency_beds, emergency_occupied, icu_beds, icu_occupied,
                   ward_beds, ward_occupied, total_beds, occupied_beds, available_beds
            FROM hospital_capacity
            WHERE hospital_id = %s
            LIMIT 1
        """, (hospital_id,))
        capacity = cur.fetchone()
        cur.close()
        
        beds = []
        if capacity:
            # Transform into bed type array
            if capacity.get('emergency_beds', 0) > 0:
                beds.append({
                    'bed_type': 'Emergency Room',
                    'total_beds': capacity.get('emergency_beds', 0),
                    'occupied_beds': capacity.get('emergency_occupied', 0),
                    'available_beds': (capacity.get('emergency_beds', 0) - capacity.get('emergency_occupied', 0))
                })
            if capacity.get('icu_beds', 0) > 0:
                beds.append({
                    'bed_type': 'ICU',
                    'total_beds': capacity.get('icu_beds', 0),
                    'occupied_beds': capacity.get('icu_occupied', 0),
                    'available_beds': (capacity.get('icu_beds', 0) - capacity.get('icu_occupied', 0))
                })
            if capacity.get('ward_beds', 0) > 0:
                beds.append({
                    'bed_type': 'Ward',
                    'total_beds': capacity.get('ward_beds', 0),
                    'occupied_beds': capacity.get('ward_occupied', 0),
                    'available_beds': (capacity.get('ward_beds', 0) - capacity.get('ward_occupied', 0))
                })
        
        capacity_payload = {
            'emergency_beds': int((capacity or {}).get('emergency_beds') or 0),
            'emergency_occupied': int((capacity or {}).get('emergency_occupied') or 0),
            'icu_beds': int((capacity or {}).get('icu_beds') or 0),
            'icu_occupied': int((capacity or {}).get('icu_occupied') or 0),
            'ward_beds': int((capacity or {}).get('ward_beds') or 0),
            'ward_occupied': int((capacity or {}).get('ward_occupied') or 0),
            'total_beds': int((capacity or {}).get('total_beds') or 0),
            'occupied_beds': int((capacity or {}).get('occupied_beds') or 0),
            'available_beds': int((capacity or {}).get('available_beds') or 0),
        }

        return jsonify({'beds': beds, 'capacity': capacity_payload})
    except Exception as e:
        cur.close()
        return jsonify({'beds': [], 'message': str(e)})


@app.route('/admin/hospitals/<int:hospital_id>/update_beds', methods=['POST'])
@login_required
def admin_hospital_update_beds(hospital_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403

    def _safe_non_negative_int(value):
        try:
            parsed = int(value)
            return max(parsed, 0)
        except Exception:
            return 0

    emergency_beds = _safe_non_negative_int(request.form.get('emergency_beds'))
    emergency_occupied = _safe_non_negative_int(request.form.get('emergency_occupied'))
    icu_beds = _safe_non_negative_int(request.form.get('icu_beds'))
    icu_occupied = _safe_non_negative_int(request.form.get('icu_occupied'))
    ward_beds = _safe_non_negative_int(request.form.get('ward_beds'))
    ward_occupied = _safe_non_negative_int(request.form.get('ward_occupied'))

    emergency_occupied = min(emergency_occupied, emergency_beds)
    icu_occupied = min(icu_occupied, icu_beds)
    ward_occupied = min(ward_occupied, ward_beds)

    total_beds = emergency_beds + icu_beds + ward_beds
    occupied_beds = emergency_occupied + icu_occupied + ward_occupied
    available_beds = max(total_beds - occupied_beds, 0)

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT id FROM hospital_capacity WHERE hospital_id = %s LIMIT 1", (hospital_id,))
        existing = cur.fetchone()

        if existing:
            cur.execute("""
                UPDATE hospital_capacity
                SET emergency_beds=%s,
                    emergency_occupied=%s,
                    icu_beds=%s,
                    icu_occupied=%s,
                    ward_beds=%s,
                    ward_occupied=%s,
                    total_beds=%s,
                    occupied_beds=%s,
                    available_beds=%s,
                    last_updated=NOW()
                WHERE hospital_id=%s
            """, (
                emergency_beds,
                emergency_occupied,
                icu_beds,
                icu_occupied,
                ward_beds,
                ward_occupied,
                total_beds,
                occupied_beds,
                available_beds,
                hospital_id,
            ))
        else:
            cur.execute("""
                INSERT INTO hospital_capacity (
                    hospital_id,
                    emergency_beds,
                    emergency_occupied,
                    icu_beds,
                    icu_occupied,
                    ward_beds,
                    ward_occupied,
                    total_beds,
                    occupied_beds,
                    available_beds,
                    last_updated
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
            """, (
                hospital_id,
                emergency_beds,
                emergency_occupied,
                icu_beds,
                icu_occupied,
                ward_beds,
                ward_occupied,
                total_beds,
                occupied_beds,
                available_beds,
            ))

        mysql.connection.commit()
        return jsonify({
            'success': True,
            'message': 'Bed capacity updated successfully.',
            'capacity': {
                'emergency_beds': emergency_beds,
                'emergency_occupied': emergency_occupied,
                'icu_beds': icu_beds,
                'icu_occupied': icu_occupied,
                'ward_beds': ward_beds,
                'ward_occupied': ward_occupied,
                'total_beds': total_beds,
                'occupied_beds': occupied_beds,
                'available_beds': available_beds,
            }
        })
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500
    finally:
        cur.close()

@app.route('/admin/hospitals/<int:hospital_id>/my_referrals_json', methods=['GET'])
@login_required
def admin_hospital_my_referrals_json(hospital_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403
    
    status = request.args.get('status', 'all')
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    base_query = """
        SELECT r.id, r.patient_name, r.chief_complaint, r.primary_diagnosis, r.priority_level,
               r.status, r.created_at, r.return_reason, r.bed_type,
               r.age, r.gender, r.patient_contact, r.street_address,
               r.history_illness, r.allergies, r.medications,
               r.blood_pressure, r.heart_rate, r.temperature, r.respiratory_rate,
               r.oxygen_saturation, r.height, r.weight, r.bmi,
               r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
               r.setup_required, r.additional_notes,
               CONCAT(u.first_name, ' ', u.last_name) AS referred_by
        FROM referrals r
        JOIN users u ON r.created_by = u.id
        WHERE r.created_by IN (SELECT id FROM users WHERE hospital_id = %s)
    """

    try:
        params = [hospital_id]
        if status != 'all':
            if status == 'returned':
                base_query += " AND LOWER(TRIM(r.status)) IN ('returned', 'returned_hospital')"
            elif status == 'failed':
                base_query += " AND LOWER(TRIM(r.status)) IN ('failed', 'cancelled')"
            else:
                base_query += " AND LOWER(TRIM(r.status)) = %s"
                params.append(status.lower())

        cur.execute(base_query + " ORDER BY r.created_at DESC", tuple(params))
        my_refs = cur.fetchall()
        cur.close()
        return jsonify({'my_referrals': my_refs})
    except Exception:
        try:
            fallback_query = """
                SELECT r.id, r.patient_name, r.chief_complaint, NULL AS primary_diagnosis, r.priority_level,
                       r.status, r.created_at, NULL AS return_reason, NULL AS bed_type,
                       NULL AS age, NULL AS gender, NULL AS patient_contact, NULL AS street_address,
                       NULL AS history_illness, NULL AS allergies, NULL AS medications,
                       NULL AS blood_pressure, NULL AS heart_rate, NULL AS temperature, NULL AS respiratory_rate,
                       NULL AS oxygen_saturation, NULL AS height, NULL AS weight, NULL AS bmi,
                       NULL AS philhealth, NULL AS urgent_case, NULL AS loc, NULL AS skin, NULL AS recommendation,
                       NULL AS setup_required, NULL AS additional_notes,
                       CONCAT(u.first_name, ' ', u.last_name) AS referred_by
                FROM referrals r
                JOIN users u ON r.created_by = u.id
                WHERE r.created_by IN (SELECT id FROM users WHERE hospital_id = %s)
            """
            params = [hospital_id]
            if status != 'all':
                if status == 'returned':
                    fallback_query += " AND LOWER(TRIM(r.status)) IN ('returned', 'returned_hospital')"
                elif status == 'failed':
                    fallback_query += " AND LOWER(TRIM(r.status)) IN ('failed', 'cancelled')"
                else:
                    fallback_query += " AND LOWER(TRIM(r.status)) = %s"
                    params.append(status.lower())

            cur.execute(fallback_query + " ORDER BY r.created_at DESC", tuple(params))
            my_refs = cur.fetchall()
            cur.close()
            return jsonify({'my_referrals': my_refs})
        except Exception as e:
            cur.close()
            return jsonify({'error': str(e)}), 500


@app.route('/admin/hospitals/<int:hospital_id>/my_referrals/<int:referral_id>/assign', methods=['POST'])
@login_required
def admin_assign_hospital_my_referral(hospital_id, referral_id):
    if current_user.role != 'admin':
        return jsonify({'error': 'unauthorized'}), 403

    target_hospital_id = request.form.get('target_hospital_id') or request.form.get('hospital_id_target')
    if not target_hospital_id:
        return jsonify({'error': 'missing target hospital'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT id FROM users WHERE hospital_id = %s LIMIT 1", (hospital_id,))
        owner = cur.fetchone()
        owner_user_id = owner.get('id') if owner else None

        if owner_user_id is None:
            return jsonify({'error': 'No hospital user found for this hospital'}), 400

        cur.execute("SELECT id, status FROM referrals WHERE id = %s AND created_by = %s", (referral_id, owner_user_id))
        referral = cur.fetchone()
        if not referral:
            return jsonify({'error': 'Referral not found for this hospital'}), 404

        cur.execute("""
            UPDATE referrals
            SET status = %s, hospital_id = %s
            WHERE id = %s
        """, ('assigned', target_hospital_id, referral_id))

        try:
            cur.execute("""
                INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at, assigned_by)
                VALUES (%s, %s, NOW(), %s)
            """, (referral_id, target_hospital_id, owner_user_id))
        except Exception:
            try:
                cur.execute("ALTER TABLE hospital_incoming_referrals ADD COLUMN assigned_by INT NULL")
                cur.execute("""
                    INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at, assigned_by)
                    VALUES (%s, %s, NOW(), %s)
                """, (referral_id, target_hospital_id, owner_user_id))
            except Exception:
                cur.execute("""
                    INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at)
                    VALUES (%s, %s, NOW())
                """, (referral_id, target_hospital_id))

        mysql.connection.commit()
        return jsonify({'ok': True})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/admin/hospitals/<int:hospital_id>/my_referrals/<int:referral_id>/cancel', methods=['POST'])
@login_required
def admin_cancel_hospital_my_referral(hospital_id, referral_id):
    if current_user.role != 'admin':
        return jsonify({'error': 'unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT id FROM users WHERE hospital_id = %s LIMIT 1", (hospital_id,))
        owner = cur.fetchone()
        owner_user_id = owner.get('id') if owner else None

        if owner_user_id is None:
            return jsonify({'error': 'No hospital user found for this hospital'}), 400

        cur.execute("SELECT id, status FROM referrals WHERE id = %s AND created_by = %s", (referral_id, owner_user_id))
        referral = cur.fetchone()
        if not referral:
            return jsonify({'error': 'Referral not found for this hospital'}), 404

        cur.execute("UPDATE referrals SET status = %s WHERE id = %s", ('cancelled', referral_id))
        mysql.connection.commit()
        return jsonify({'ok': True})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

# ---------------------- Admin RHU List ----------------------
@app.route('/admin/rhus')
@login_required
def admin_rhu_list():
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Detect whether the users table has a legacy `lgu_id` column to avoid SQL errors
        db_name = app.config.get('MYSQL_DB') or None
        has_lgu = False
        try:
            if db_name:
                cur.execute("""
                    SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' AND COLUMN_NAME='lgu_id'
                """, (db_name,))
                has_lgu = cur.fetchone() is not None
        except Exception:
            # If information schema query fails, fall back to assuming no lgu_id
            has_lgu = False

        if has_lgu:
            join_condition = "(u.rhu_id = r.id OR u.lgu_id = r.id)"
        else:
            join_condition = "u.rhu_id = r.id"

        query = f"""
            SELECT r.id, r.name, r.latitude, r.longitude,
                   COUNT(u.id) AS user_count
            FROM rhu_list r
            LEFT JOIN users u ON {join_condition} AND u.is_active = 1
            GROUP BY r.id
            ORDER BY r.name
        """
        cur.execute(query)
        rhus = cur.fetchall()
        # Normalize fields expected by template: `location`, `contact_number`, `created_at`
        for r in rhus:
            lat = r.get('latitude') if isinstance(r, dict) else None
            lon = r.get('longitude') if isinstance(r, dict) else None
            if lat is not None and lon is not None:
                r['location'] = f"{lat}, {lon}"
            else:
                r['location'] = None
            if 'contact_number' not in r:
                r['contact_number'] = None
            if 'created_at' not in r:
                r['created_at'] = None
    except Exception:
        rhus = []
    finally:
        cur.close()
    return render_template('admin_rhu_list.html', rhus=rhus)


@app.route('/admin/rhus/add', methods=['POST'])
@login_required
def admin_add_rhu():
    if current_user.role != "admin":
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    rhu_name = (request.form.get('name') or '').strip()
    latitude_raw = (request.form.get('latitude') or '').strip()
    longitude_raw = (request.form.get('longitude') or '').strip()

    if len(rhu_name) < 2:
        return jsonify({'success': False, 'message': 'RHU name must be at least 2 characters.'}), 400

    if not latitude_raw or not longitude_raw:
        return jsonify({'success': False, 'message': 'Latitude and longitude are required.'}), 400

    try:
        latitude = float(latitude_raw)
        longitude = float(longitude_raw)
    except Exception:
        return jsonify({'success': False, 'message': 'Latitude/longitude must be valid numbers.'}), 400

    if latitude < -90 or latitude > 90:
        return jsonify({'success': False, 'message': 'Latitude must be between -90 and 90.'}), 400

    if longitude < -180 or longitude > 180:
        return jsonify({'success': False, 'message': 'Longitude must be between -180 and 180.'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT id FROM rhu_list WHERE LOWER(name) = LOWER(%s) LIMIT 1", (rhu_name,))
        existing = cur.fetchone()
        if existing:
            return jsonify({'success': False, 'message': 'RHU already exists.'}), 409

        cur.execute(
            "INSERT INTO rhu_list (name, latitude, longitude) VALUES (%s, %s, %s)",
            (rhu_name, latitude, longitude)
        )
        rhu_id = cur.lastrowid
        mysql.connection.commit()

        return jsonify({
            'success': True,
            'message': 'RHU added successfully.',
            'rhu': {
                'id': rhu_id,
                'name': rhu_name,
                'latitude': latitude,
                'longitude': longitude,
                'contact': None,
            }
        }), 201
    except Exception:
        mysql.connection.rollback()
        app.logger.exception("Failed to add RHU from admin_rhu_list")
        return jsonify({'success': False, 'message': 'Unable to add RHU right now.'}), 500
    finally:
        cur.close()


@app.route('/admin/rhus/<int:rhu_id>/outgoing_json')
@login_required
def admin_rhu_outgoing_json(rhu_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403

    status = (request.args.get('status') or 'all').strip().lower()
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        sql = """
            SELECT
                r.id,
                r.patient_name,
                r.priority_level,
                r.chief_complaint,
                r.status,
                r.created_at,
                r.age,
                r.gender,
                r.primary_diagnosis,
                r.history_illness,
                r.allergies,
                r.medications,
                r.blood_pressure,
                r.heart_rate,
                r.temperature,
                r.respiratory_rate,
                r.oxygen_saturation,
                r.height,
                r.weight,
                r.bmi,
                NULL AS patient_address,
                r.patient_contact,
                r.philhealth,
                r.urgent_case,
                r.setup_required,
                CONCAT(u.first_name, ' ', u.last_name) AS referred_by,
                COALESCE(h.name, hu.name, 'N/A') AS destination_hospital
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            LEFT JOIN hospital_list hu ON u.hospital_id = hu.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
        """
        params = [rhu_id]
        if status != 'all':
            sql += " AND LOWER(TRIM(r.status)) = %s"
            params.append(status)
        sql += " ORDER BY r.created_at DESC"

        cur.execute(sql, tuple(params))
        outgoing = cur.fetchall() or []
        return jsonify({'outgoing': outgoing})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/admin/rhus/<int:rhu_id>/my_referrals_json')
@login_required
def admin_rhu_my_referrals_json(rhu_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403

    status = (request.args.get('status') or 'all').strip().lower()
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        sql = """
            SELECT
                r.id,
                r.patient_name,
                r.priority_level,
                r.chief_complaint,
                r.status,
                r.created_at,
                r.age,
                r.gender,
                r.primary_diagnosis,
                r.history_illness,
                r.allergies,
                r.medications,
                r.blood_pressure,
                r.heart_rate,
                r.temperature,
                r.respiratory_rate,
                r.oxygen_saturation,
                r.height,
                r.weight,
                r.bmi,
                NULL AS patient_address,
                r.patient_contact,
                r.philhealth,
                r.urgent_case,
                r.setup_required,
                CONCAT(u.first_name, ' ', u.last_name) AS referred_by,
                COALESCE(h.name, hu.name, 'N/A') AS destination_hospital
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            LEFT JOIN hospital_list hu ON u.hospital_id = hu.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
        """
        params = [rhu_id]
        if status != 'all':
            sql += " AND LOWER(TRIM(r.status)) = %s"
            params.append(status)
        sql += " ORDER BY r.created_at DESC"

        cur.execute(sql, tuple(params))
        rows = cur.fetchall() or []
        return jsonify({'my_referrals': rows})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/admin/rhus/<int:rhu_id>/discharged_json')
@login_required
def admin_rhu_discharged_json(rhu_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT r.id AS referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                   r.secondary_diagnosis, r.bed_type, r.discharged_at, r.created_at,
                   r.age, r.gender, r.present_address AS patient_address, r.patient_contact,
                   r.priority_level, r.history_illness, r.allergies, r.medications,
                   r.blood_pressure, r.heart_rate, r.temperature, r.bmi, r.philhealth,
                   r.urgent_case, r.loc, r.skin, r.recommendation, r.setup_required,
                   r.additional_notes, r.surname, r.first_name, r.middle_name, r.suffix,
                   r.birthdate, r.civil_status, r.education, r.occupation, r.province,
                   r.municipality, r.barangay, r.street_address, r.special_categories,
                   r.source_info_name, r.relationship, r.complaint_duration, r.respiratory_rate,
                   r.oxygen_saturation, r.height, r.weight, r.other_insurance, r.insurance_status,
                   r.family_history, r.past_medical_history, r.ward_specify, r.attachments,
                   r.email, r.extremities, r.clinical_findings, r.icd_code, r.discharge_method,
                   h.name AS hospital_name
            FROM referrals r
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            WHERE r.rhu_id = %s AND r.discharged_at IS NOT NULL
            ORDER BY r.discharged_at DESC
            LIMIT 1000
        """, (rhu_id,))
        rows = cur.fetchall() or []
        return jsonify({'discharged': rows})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/admin/rhus/<int:rhu_id>/hospital_responses_json')
@login_required
def admin_rhu_hospital_responses_json(rhu_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403

    response_type = (request.args.get('type') or 'all').strip().lower()
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        sql = """
            SELECT
                r.id,
                r.patient_name,
                COALESCE(h.name, hu.name, 'N/A') AS hospital_name,
                CASE
                    WHEN LOWER(TRIM(r.status)) IN ('failed', 'rejected', 'returned', 'cancelled') THEN 'rejected'
                    WHEN LOWER(TRIM(r.status)) IN ('accepted', 'assigned', 'transported', 'completed', 'successful', 'received') THEN 'accepted'
                    ELSE 'pending'
                END AS response_type,
                CONCAT('Referral status: ', COALESCE(r.status, 'pending')) AS message,
                r.created_at
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            LEFT JOIN hospital_list hu ON u.hospital_id = hu.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
        """
        params = [rhu_id]
        if response_type in ('accepted', 'rejected'):
            if response_type == 'accepted':
                sql += " AND LOWER(TRIM(r.status)) IN ('accepted', 'assigned', 'transported', 'completed', 'successful', 'received')"
            else:
                sql += " AND LOWER(TRIM(r.status)) IN ('failed', 'rejected', 'returned', 'cancelled')"
        sql += " ORDER BY r.created_at DESC"

        cur.execute(sql, tuple(params))
        responses = cur.fetchall() or []
        return jsonify({'responses': responses})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/admin/rhus/<int:rhu_id>/stats_json')
@login_required
def admin_rhu_stats_json(rhu_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT COUNT(*) AS total_referrals
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
        """, (rhu_id,))
        total = cur.fetchone() or {'total_referrals': 0}

        cur.execute("""
            SELECT COUNT(*) AS pending_referrals
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.rhu_id = %s AND u.role = 'rhu' AND LOWER(TRIM(r.status)) = 'pending'
        """, (rhu_id,))
        pending = cur.fetchone() or {'pending_referrals': 0}

        cur.execute("""
            SELECT COUNT(*) AS accepted_referrals
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
              AND LOWER(TRIM(r.status)) IN ('accepted', 'assigned', 'transported', 'completed', 'successful', 'received')
        """, (rhu_id,))
        accepted = cur.fetchone() or {'accepted_referrals': 0}

        cur.execute("""
            SELECT COUNT(*) AS rejected_referrals
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
              AND LOWER(TRIM(r.status)) IN ('failed', 'rejected', 'returned', 'cancelled')
        """, (rhu_id,))
        rejected = cur.fetchone() or {'rejected_referrals': 0}

        cur.execute("""
            SELECT COALESCE(h.name, hu.name, 'N/A') AS name, COUNT(*) AS count
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            LEFT JOIN hospital_list hu ON u.hospital_id = hu.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
            GROUP BY COALESCE(h.name, hu.name, 'N/A')
            ORDER BY count DESC
            LIMIT 5
        """, (rhu_id,))
        top_hospitals = cur.fetchall() or []

        cur.execute("""
            SELECT COALESCE(NULLIF(TRIM(r.priority_level), ''), 'Normal') AS priority_level, COUNT(*) AS count
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
            GROUP BY COALESCE(NULLIF(TRIM(r.priority_level), ''), 'Normal')
            ORDER BY count DESC
        """, (rhu_id,))
        priority_stats = cur.fetchall() or []

        return jsonify({
            'total_referrals': int(total.get('total_referrals') or 0),
            'pending_referrals': int(pending.get('pending_referrals') or 0),
            'accepted_referrals': int(accepted.get('accepted_referrals') or 0),
            'rejected_referrals': int(rejected.get('rejected_referrals') or 0),
            'top_hospitals': top_hospitals,
            'priority_stats': priority_stats,
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/admin/rhus/<int:rhu_id>/referrals/<int:referral_id>/status', methods=['POST'])
@login_required
def admin_rhu_update_referral_status(rhu_id, referral_id):
    if current_user.role != "admin":
        return jsonify({'error': 'unauthorized'}), 403

    allowed_statuses = {'pending', 'assigned', 'accepted', 'transported', 'completed', 'successful', 'failed', 'returned', 'cancelled'}
    new_status = (request.json or {}).get('status', '')
    new_status = str(new_status).strip().lower()
    if new_status not in allowed_statuses:
        return jsonify({'error': 'invalid status'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT r.id
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.id = %s AND r.rhu_id = %s AND u.role = 'rhu'
            LIMIT 1
        """, (referral_id, rhu_id))
        row = cur.fetchone()
        if not row:
            return jsonify({'error': 'referral not found'}), 404

        cur.execute("UPDATE referrals SET status = %s WHERE id = %s", (new_status, referral_id))
        mysql.connection.commit()
        return jsonify({'ok': True})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/admin/hospitals/options_json')
@login_required
def admin_hospital_options_json():
    if current_user.role != 'admin':
        return jsonify({'error': 'unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT id, name FROM hospital_list ORDER BY name")
        hospitals = cur.fetchall() or []
        return jsonify({'hospitals': hospitals})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/admin/rhus/<int:rhu_id>/referrals/<int:referral_id>/assign_hospital', methods=['POST'])
@login_required
def admin_rhu_assign_hospital(rhu_id, referral_id):
    if current_user.role != 'admin':
        return jsonify({'error': 'unauthorized'}), 403

    payload = request.get_json(silent=True) or request.form or {}
    hospital_id = payload.get('hospital_id')
    if not hospital_id:
        return jsonify({'error': 'missing hospital_id'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT r.id, r.patient_name
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.id = %s AND r.rhu_id = %s AND u.role = 'rhu'
            LIMIT 1
        """, (referral_id, rhu_id))
        referral = cur.fetchone()
        if not referral:
            return jsonify({'error': 'referral not found'}), 404

        cur.execute("SELECT id, name FROM hospital_list WHERE id = %s LIMIT 1", (hospital_id,))
        hospital = cur.fetchone()
        if not hospital:
            return jsonify({'error': 'hospital not found'}), 404

        cur.execute("UPDATE referrals SET hospital_id = %s, status = %s WHERE id = %s", (hospital_id, 'assigned', referral_id))

        # Keep only the latest receiving hospital assignment for this referral.
        cur.execute("DELETE FROM hospital_incoming_referrals WHERE referral_id = %s", (referral_id,))
        try:
            cur.execute("""
                INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at, assigned_by)
                VALUES (%s, %s, NOW(), %s)
            """, (referral_id, hospital_id, current_user.id))
        except Exception:
            try:
                cur.execute("ALTER TABLE hospital_incoming_referrals ADD COLUMN assigned_by INT NULL")
                cur.execute("""
                    INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at, assigned_by)
                    VALUES (%s, %s, NOW(), %s)
                """, (referral_id, hospital_id, current_user.id))
            except Exception:
                cur.execute("""
                    INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at)
                    VALUES (%s, %s, NOW())
                """, (referral_id, hospital_id))

        # Notify receiving hospital users without blocking assignment.
        try:
            title = "New RHU referral assigned"
            patient_name = referral.get('patient_name')
            hospital_name = hospital.get('name')
            if patient_name and hospital_name:
                message = f"Referral for {patient_name} was assigned to {hospital_name}."
            elif patient_name:
                message = f"Referral for {patient_name} was assigned to your hospital."
            else:
                message = "A new RHU referral was assigned to your hospital."
            _notify_hospital_users(cur, int(hospital_id), int(referral_id), title, message, notif_type='assigned')
        except Exception:
            pass

        mysql.connection.commit()
        return jsonify({'ok': True})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


# ---------------------- Generate RHU Report (CSV) ----------------------
@app.route('/admin/reports/generate_rhu/<int:rhu_id>')
@login_required
def generate_rhu_report(rhu_id):
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    try:
        # Get RHU info
        cur.execute("SELECT id, name FROM rhu_list WHERE id=%s", (rhu_id,))
        rhu = cur.fetchone()
        if not rhu:
            flash('RHU not found', 'danger')
            return redirect(url_for('admin_reports'))

        # Fetch referrals for this RHU - use actual columns that exist
        cur.execute("""
            SELECT r.id, r.patient_name, r.age, r.gender, r.status, r.created_at, 
                   r.priority_level, r.chief_complaint,
                   COALESCE(h.name, 'N/A') as hospital_name
            FROM referrals r
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            WHERE r.rhu_id=%s 
            ORDER BY r.created_at DESC
        """, (rhu_id,))
        rows = cur.fetchall() or []

        # If no rows found, inform user and redirect back (do this before writing files)
        if len(rows) == 0:
            app.logger.info(f"No referrals found for RHU id={rhu_id}, name={rhu.get('name')}")
            flash('Walang referrals para sa RHU na ito. Hindi gumawa ng report.', 'info')
            cur.close()
            return redirect(url_for('admin_reports'))

        app.logger.info(f"Generating RHU report for id={rhu_id}, name={rhu.get('name')}, rows={len(rows)}")

        # Generate PDF
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=18)
        elements = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=16, textColor=colors.HexColor('#014421'), alignment=TA_CENTER)
        elements.append(Paragraph(f"RHU Referral Report: {rhu.get('name')}", title_style))
        elements.append(Spacer(1, 12))
        
        # Subtitle
        subtitle_style = ParagraphStyle('Subtitle', parent=styles['Normal'], fontSize=10, textColor=colors.grey, alignment=TA_CENTER)
        elements.append(Paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y %I:%M %p')}", subtitle_style))
        elements.append(Spacer(1, 20))
        
        # Table data
        data = [['ID', 'Patient', 'Age', 'Gender', 'Status', 'Priority', 'Hospital']]
        for row in rows:
            data.append([
                str(row.get('id', '')),
                str(row.get('patient_name', ''))[:20],
                str(row.get('age', '')),
                str(row.get('gender', ''))[:1],
                str(row.get('status', ''))[:10],
                str(row.get('priority_level', ''))[:8],
                str(row.get('hospital_name', ''))[:15]
            ])
        
        # Create table
        table = Table(data, colWidths=[0.6*inch, 1.8*inch, 0.5*inch, 0.5*inch, 0.8*inch, 0.7*inch, 1.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#014421')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f5f5')])
        ]))
        elements.append(table)
        
        # Build PDF
        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()

        # Save PDF file to static/uploads/reports
        reports_dir = os.path.join('static', 'uploads', 'reports')
        os.makedirs(reports_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        filename = f"rhu_{rhu_id}_report_{timestamp}.pdf"
        filepath = os.path.join(reports_dir, filename)
        try:
            with open(filepath, 'wb') as f:
                f.write(pdf_bytes)
            app.logger.info(f"Saved RHU report to {filepath}")
        except Exception as write_err:
            app.logger.exception(f"Failed to write RHU report to disk for rhu_id={rhu_id}: {write_err}")
            flash('Failed to save report to server. Please check server logs.', 'danger')
            return redirect(url_for('admin_reports'))

        # Record in reports table if exists
        try:
            cur2 = mysql.connection.cursor()
            cur2.execute("INSERT INTO reports (name, type, status, generated_date, generated_by, `format`, record_count, file_path) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                         (f"RHU {rhu.get('name')} Report", 'rhu', 'completed', datetime.now(), current_user.full_name, 'pdf', len(rows), filepath))
            mysql.connection.commit()
            cur2.close()
        except Exception as db_err:
            app.logger.exception(f"Failed to insert report metadata for rhu_id={rhu_id}: {db_err}")
            # Do not block user on metadata insert failure
            pass

        # If debug=1 is provided, return a human-readable diagnostic page instead of streaming the file
        if request.args.get('debug') == '1':
            try:
                files_here = [f for f in os.listdir(reports_dir) if f.startswith(f"rhu_{rhu_id}_report_")]
            except Exception:
                files_here = []
            details_html = f"<h3>RHU Report Debug</h3>"
            details_html += f"<p>RHU: {rhu.get('name')} (id={rhu_id})</p>"
            details_html += f"<p>Referrals found: {len(rows)}</p>"
            details_html += f"<p>Saved file: {filename} ({'exists' if os.path.exists(filepath) else 'missing'})</p>"
            details_html += "<h4>Sample rows (first 10):</h4><pre>"
            for r in rows[:10]:
                details_html += str(r) + "\n"
            details_html += "</pre>"
            details_html += "<p><a href='" + url_for('admin_reports') + "'>Back to Reports</a></p>"
            return details_html

        # Return PDF as attachment
        try:
            app.logger.info(f"Attempting to stream RHU report {filename} to client")
            return send_file(
                io.BytesIO(pdf_bytes),
                mimetype='application/pdf',
                as_attachment=True,
                download_name=filename
            )
        except Exception as stream_err:
            app.logger.exception(f"Streaming report failed for {filename}: {stream_err}")
            static_path = os.path.join('uploads', 'reports', filename)
            flash(f'Report generated and saved as {filename}. Please download it from the server.', 'success')
            return redirect(url_for('static', filename=static_path))

    except Exception as e:
        app.logger.exception(f"Unhandled error while generating RHU report for rhu_id={rhu_id}: {e}")
        try:
            cur.close()
        except Exception:
            pass
        flash('An unexpected error occurred while generating the report. Check server logs for details.', 'danger')
        return redirect(url_for('admin_reports'))
    finally:
        try:
            cur.close()
        except Exception:
            pass


@app.route('/admin/reports/generate_hospital/<int:hospital_id>')
@login_required
def generate_hospital_report(hospital_id):
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    try:
        # Get Hospital info
        cur.execute("SELECT id, name FROM hospital_list WHERE id=%s", (hospital_id,))
        hospital = cur.fetchone()
        if not hospital:
            flash('Hospital not found', 'danger')
            return redirect(url_for('admin_reports'))

        # Fetch referrals for this Hospital from hospital_incoming_referrals
        cur.execute("""
            SELECT hir.referral_id as id, r.patient_name, r.age, r.gender, r.status, 
                   hir.assigned_at as created_at, r.priority_level, r.chief_complaint,
                   COALESCE(rhu.name, 'N/A') as rhu_name,
                   hir.accepted_at, hir.admitted_at, hir.discharged_at
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            LEFT JOIN rhu_list rhu ON r.rhu_id = rhu.id
            WHERE hir.hospital_id=%s 
            ORDER BY hir.assigned_at DESC
        """, (hospital_id,))
        rows = cur.fetchall() or []

        # If no rows found, inform user and redirect back
        if len(rows) == 0:
            app.logger.info(f"No referrals found for Hospital id={hospital_id}, name={hospital.get('name')}")
            flash('Walang referrals para sa Hospital na ito. Hindi gumawa ng report.', 'info')
            cur.close()
            return redirect(url_for('admin_reports'))

        app.logger.info(f"Generating Hospital report for id={hospital_id}, name={hospital.get('name')}, rows={len(rows)}")

        # Generate PDF
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=30, leftMargin=30, topMargin=30, bottomMargin=18)
        elements = []
        styles = getSampleStyleSheet()
        
        # Title
        title_style = ParagraphStyle('CustomTitle', parent=styles['Heading1'], fontSize=16, textColor=colors.HexColor('#014421'), alignment=TA_CENTER)
        elements.append(Paragraph(f"Hospital Referral Report: {hospital.get('name')}", title_style))
        elements.append(Spacer(1, 12))
        
        # Subtitle
        subtitle_style = ParagraphStyle('Subtitle', parent=styles['Normal'], fontSize=10, textColor=colors.grey, alignment=TA_CENTER)
        elements.append(Paragraph(f"Generated: {datetime.now().strftime('%B %d, %Y %I:%M %p')}", subtitle_style))
        elements.append(Spacer(1, 20))
        
        # Table data
        data = [['ID', 'Patient', 'Age', 'Gender', 'Status', 'Priority', 'RHU']]
        for row in rows:
            data.append([
                str(row.get('id', '')),
                str(row.get('patient_name', ''))[:20],
                str(row.get('age', '')),
                str(row.get('gender', ''))[:1],
                str(row.get('status', ''))[:10],
                str(row.get('priority_level', ''))[:8],
                str(row.get('rhu_name', ''))[:15]
            ])
        
        # Create table
        table = Table(data, colWidths=[0.6*inch, 1.8*inch, 0.5*inch, 0.5*inch, 0.8*inch, 0.7*inch, 1.5*inch])
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#014421')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 9),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 8),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
            ('FONTSIZE', (0, 1), (-1, -1), 8),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.HexColor('#f5f5f5')])
        ]))
        elements.append(table)
        
        # Build PDF
        doc.build(elements)
        pdf_bytes = buffer.getvalue()
        buffer.close()

        # Save PDF file to static/uploads/reports
        reports_dir = os.path.join('static', 'uploads', 'reports')
        os.makedirs(reports_dir, exist_ok=True)
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        filename = f"hospital_{hospital_id}_report_{timestamp}.pdf"
        filepath = os.path.join(reports_dir, filename)
        try:
            with open(filepath, 'wb') as f:
                f.write(pdf_bytes)
            app.logger.info(f"Saved Hospital report to {filepath}")
        except Exception as write_err:
            app.logger.exception(f"Failed to write Hospital report to disk for hospital_id={hospital_id}: {write_err}")
            flash('Failed to save report to server. Please check server logs.', 'danger')
            return redirect(url_for('admin_reports'))

        # Record in reports table if exists
        try:
            cur2 = mysql.connection.cursor()
            cur2.execute("INSERT INTO reports (name, type, status, generated_date, generated_by, `format`, record_count, file_path) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
                         (f"Hospital {hospital.get('name')} Report", 'hospital', 'completed', datetime.now(), current_user.full_name, 'pdf', len(rows), filepath))
            mysql.connection.commit()
            cur2.close()
        except Exception as db_err:
            app.logger.exception(f"Failed to insert report metadata for hospital_id={hospital_id}: {db_err}")
            pass

        # Return PDF as attachment
        try:
            app.logger.info(f"Attempting to stream Hospital report {filename} to client")
            return send_file(
                io.BytesIO(pdf_bytes),
                mimetype='application/pdf',
                as_attachment=True,
                download_name=filename
            )
        except Exception as stream_err:
            app.logger.exception(f"Streaming report failed for {filename}: {stream_err}")
            static_path = os.path.join('uploads', 'reports', filename)
            flash(f'Report generated and saved as {filename}. Please download it from the server.', 'success')
            return redirect(url_for('static', filename=static_path))

    except Exception as e:
        app.logger.exception(f"Unhandled error while generating Hospital report for hospital_id={hospital_id}: {e}")
        try:
            cur.close()
        except Exception:
            pass
        flash('An unexpected error occurred while generating the report. Check server logs for details.', 'danger')
        return redirect(url_for('admin_reports'))
    finally:
        try:
            cur.close()
        except Exception:
            pass

@app.route('/admin/rhus_debug')
@login_required
def admin_rhus_debug():
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        db_name = app.config.get('MYSQL_DB') or None
        has_lgu = False
        try:
            if db_name:
                cur.execute("""
                    SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' AND COLUMN_NAME='lgu_id'
                """, (db_name,))
                has_lgu = cur.fetchone() is not None
        except Exception:
            has_lgu = False

        join_condition = "(u.rhu_id = r.id OR u.lgu_id = r.id)" if has_lgu else "u.rhu_id = r.id"

        query = f"""
            SELECT r.id, r.name, r.latitude, r.longitude,
                   COUNT(u.id) AS user_count
            FROM rhu_list r
            LEFT JOIN users u ON {join_condition} AND u.is_active = 1
            GROUP BY r.id
            HAVING COUNT(u.id) > 0
            ORDER BY r.name
        """
        cur.execute(query)
        rows = cur.fetchall()
        for r in rows:
            lat = r.get('latitude') if isinstance(r, dict) else None
            lon = r.get('longitude') if isinstance(r, dict) else None
            if lat is not None and lon is not None:
                r['location'] = f"{lat}, {lon}"
            else:
                r['location'] = None
            if 'contact_number' not in r:
                r['contact_number'] = None
            if 'created_at' not in r:
                r['created_at'] = None
    except Exception as e:
        rows = []
        error = str(e)
    finally:
        cur.close()

    html = "<h3>RHU Debug</h3>"
    html += f"<p>Detected lgu_id: {has_lgu}</p>"
    html += f"<p>Join condition: {join_condition}</p>"
    if rows:
        html += "<pre>" + json.dumps(rows, default=str, indent=2) + "</pre>"
    else:
        html += "<p>No rows returned.</p>"
        if 'error' in locals():
            html += f"<p>Error: {error}</p>"
    return html

# ---------------------- User Management ----------------------
@app.route('/admin/usermanagement', methods=['GET', 'POST'])
@login_required
def usermanagement():
    if current_user.role != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("SELECT id, name FROM rhu_list")
    rhu_list = cur.fetchall()
    cur.execute("SELECT id, name FROM hospital_list")
    hospital_list = cur.fetchall()

    if request.method == 'POST':
        first_name = request.form['first_name']
        last_name = request.form['last_name']
        email = request.form['email']
        password = request.form['password']
        # Ensure role is always lowercase and not empty
        role = request.form.get('role', '').strip().lower()
        rhu_id = request.form.get('rhu_id')
        hospital_id = request.form.get('hospital_id')

        cur.execute("SELECT id FROM users WHERE email=%s", (email,))
        existing_email = cur.fetchone()
        if existing_email:
            flash("❌ Email already exists!", "danger")
            cur.close()
            return redirect(url_for("usermanagement"))

        profile = None
        if 'profile' in request.files:
            file = request.files['profile']
            if file.filename != '':
                profile = file.filename
                file.save(os.path.join("static/uploads", profile))

        hashed_pw = bcrypt.generate_password_hash(password).decode('utf-8')

        # Fix: always insert the role value, even if it's 'rhu'
        cur.execute("""
            INSERT INTO users (first_name, last_name, email, password, role, rhu_id, hospital_id, profile)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, (first_name, last_name, email, hashed_pw, role,
              int(rhu_id) if rhu_id else None,
              int(hospital_id) if hospital_id else None,
              profile))
        mysql.connection.commit()
        flash("✅ User created successfully!", "success")

    cur.execute("""
        SELECT u.id, u.first_name, u.last_name, u.email, u.role,
               r.name AS rhu_name, h.name AS hospital_name,
               u.created_at, u.profile
        FROM users u
        LEFT JOIN rhu_list r ON u.rhu_id = r.id
        LEFT JOIN hospital_list h ON u.hospital_id = h.id
        WHERE u.is_active = 1
        ORDER BY u.role ASC, u.id DESC
    """)
    users = cur.fetchall()

    cur.execute("SELECT COUNT(*) FROM users WHERE is_active=1")
    user_count = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND is_active=1")
    admin_count = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM users WHERE role='rhu' AND is_active=1")
    rhu_count = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM users WHERE role='driver' AND is_active=1")
    driver_count = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM users WHERE role='hospital' AND is_active=1")
    hospital_count = cur.fetchone()[0]

    cur.execute("""
        SELECT u.id, u.first_name, u.last_name, u.email, u.role,
               r.name AS rhu_name, h.name AS hospital_name,
               u.created_at, u.profile,
             u.created_at AS archived_at
        FROM users u
        LEFT JOIN rhu_list r ON u.rhu_id = r.id
        LEFT JOIN hospital_list h ON u.hospital_id = h.id
        WHERE u.is_active = 0
        ORDER BY u.id DESC
    """)
    archived_users = cur.fetchall()

    cur.close()

    return render_template("admin_usermanagement.html",
                           rhu_list=rhu_list,
                           hospital_list=hospital_list,
                           users=users,
                           archived_users=archived_users,
                           total_users=user_count,
                           user_count=user_count,
                           admin_count=admin_count,
                           rhu_count=rhu_count,
                           driver_count=driver_count,
                           hospital_count=hospital_count)

# ---------------------- Archive Users ----------------------
@app.route('/admin/archived_users/<int:user_id>')
@login_required
def archived_users(user_id):
    if current_user.role != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("UPDATE users SET is_active=0 WHERE id=%s", (user_id,))
    mysql.connection.commit()
    cur.close()
    flash("✅ User archived successfully!", "info")
    return redirect(url_for('usermanagement', open_archived='1'))


@app.route('/admin/restore_user/<int:user_id>')
@login_required
def restore_user(user_id):
    if current_user.role != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("UPDATE users SET is_active=1 WHERE id=%s", (user_id,))
    mysql.connection.commit()
    cur.close()
    flash("✅ User restored successfully!", "success")
    return redirect(url_for('usermanagement', open_archived='1'))


@app.route('/admin/permanent_delete_user/<int:user_id>')
@login_required
def permanent_delete_user(user_id):
    if current_user.role != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor()
    cur.execute("DELETE FROM users WHERE id=%s", (user_id,))
    mysql.connection.commit()
    cur.close()
    flash("✅ User deleted permanently!", "success")
    return redirect(url_for('usermanagement', open_archived='1'))

@app.route('/admin/archived_users')
@login_required
def list_archived_users():
    if current_user.role != "admin":
        flash("Unauthorized access!", "danger")
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT u.id, u.first_name, u.last_name, u.email, u.role,
               r.name AS rhu_name, h.name AS hospital_name,
             u.created_at, u.profile,
             u.created_at AS archived_at
        FROM users u
        LEFT JOIN rhu_list r ON u.rhu_id = r.id
        LEFT JOIN hospital_list h ON u.hospital_id = h.id
        WHERE u.is_active=0
        ORDER BY u.id DESC
    """)
    archived_users = cur.fetchall()
    cur.close()
    return render_template("admin_archived_users.html", users=archived_users)

# ---------------------- Forgot Password with OTP ----------------------

def generate_otp():
    """Generate a 6-digit OTP code"""
    return ''.join(random.choices(string.digits, k=6))

def send_otp_email(email, otp_code):
    """Send OTP via Gmail"""
    try:
        msg = Message(
            subject='PHO Laguna - Password Reset OTP',
            recipients=[email],
            sender='pholaguna25@gmail.com',
            html=f"""
            <html>
                <body style="font-family: Arial, sans-serif; background-color: #f3f4f6; padding: 20px;">
                    <div style="background-color: white; padding: 30px; border-radius: 8px; max-width: 500px; margin: 0 auto;">
                        <h2 style="color: #014421; margin-bottom: 20px;">Password Reset Request</h2>
                        <p style="color: #6c757d; margin-bottom: 15px;">
                            We received a request to reset your password for your PHO Laguna account.
                        </p>
                        <p style="color: #6c757d; margin-bottom: 20px;">
                            Use the OTP code below to proceed with resetting your password:
                        </p>
                        <div style="background-color: #014421; color: white; padding: 15px; border-radius: 6px; text-align: center; margin-bottom: 20px;">
                            <p style="font-size: 32px; letter-spacing: 5px; margin: 0; font-weight: bold;">{otp_code}</p>
                        </div>
                        <p style="color: #6c757d; font-size: 14px; margin-bottom: 15px;">
                            <strong>This OTP is valid for 15 minutes only.</strong>
                        </p>
                        <p style="color: #6c757d; font-size: 14px; margin-bottom: 20px;">
                            If you did not request a password reset, please ignore this email or contact us immediately.
                        </p>
                        <hr style="border: none; border-top: 1px solid #ddd; margin: 20px 0;">
                        <p style="color: #6c757d; font-size: 12px; margin: 0;">
                            PHO Laguna Patient Referral System<br>
                            Secure Password Reset Service
                        </p>
                    </div>
                </body>
            </html>
            """
        )
        mail.send(msg)
        print(f"✅ OTP email sent successfully to {email}")
        return True
    except Exception as e:
        print(f"❌ ERROR sending OTP email: {str(e)}")
        print(f"   Email: {email}")
        print(f"   Exception type: {type(e).__name__}")
        return False

@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email', '').strip()
        
        # Check if email exists in database
        cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cur.execute("SELECT id, email, first_name FROM users WHERE email=%s AND is_active=1", (email,))
        user = cur.fetchone()
        cur.close()

        if not user:
            flash("No active account found with that email address.", "danger")
            return render_template("login.html", auth_step='forgot', auth_email=email, open_login_modal=True)

        # Generate OTP
        otp_code = generate_otp()
        expires_at = datetime.now() + timedelta(minutes=15)
        
        # Store OTP in database
        cur = mysql.connection.cursor()
        try:
            # Delete any previous OTPs for this email
            cur.execute("DELETE FROM password_reset_otp WHERE email=%s", (email,))
            
            # Insert new OTP
            cur.execute("""
                INSERT INTO password_reset_otp (user_id, email, otp_code, expires_at)
                VALUES (%s, %s, %s, %s)
            """, (user['id'], email, otp_code, expires_at))
            mysql.connection.commit()
            print(f"✅ OTP stored in database for {email}")
        except Exception as e:
            print(f"❌ ERROR storing OTP: {str(e)}")
            print(f"   User ID: {user['id']}, Email: {email}")
            flash("Error storing OTP in database. Please try again.", "danger")
            cur.close()
            return render_template("login.html", auth_step='forgot', auth_email=email, open_login_modal=True)
        finally:
            cur.close()

        # Send OTP via email
        print(f"\n📧 Attempting to send OTP email to {email}...")
        if send_otp_email(email, otp_code):
            flash(f"✅ OTP sent to {email}. Check your email and enter the code.", "success")
            return redirect(url_for('verify_otp', email=email))
        else:
            print(f"❌ Failed to send OTP email")
            flash("Failed to send OTP email. Please check your email address and try again.", "danger")
            return render_template("login.html", auth_step='forgot', auth_email=email, open_login_modal=True)

    return render_template("login.html", auth_step='forgot', open_login_modal=True)

@app.route('/verify_otp', methods=['GET', 'POST'])
def verify_otp():
    email = request.args.get('email')
    
    if not email:
        flash("Invalid request. Please start again.", "danger")
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        otp_code = request.form.get('otp', '').strip()
        
        # Verify OTP
        cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cur.execute("""
            SELECT id, user_id FROM password_reset_otp
            WHERE email=%s AND otp_code=%s AND is_verified=FALSE
            AND expires_at > NOW()
        """, (email, otp_code))
        otp_record = cur.fetchone()
        cur.close()

        if not otp_record:
            flash("❌ Invalid or expired OTP. Please try again.", "danger")
            return render_template("login.html", auth_step='otp', auth_email=email, open_login_modal=True)

        # Mark OTP as verified
        cur = mysql.connection.cursor()
        cur.execute("UPDATE password_reset_otp SET is_verified=TRUE WHERE id=%s", (otp_record['id'],))
        mysql.connection.commit()
        cur.close()

        flash("✅ OTP verified! Now set your new password.", "success")
        return redirect(url_for('reset_password_form', email=email, verified=True))

    return render_template("login.html", auth_step='otp', auth_email=email, open_login_modal=True)

@app.route('/reset_password', methods=['GET', 'POST'])
def reset_password_form():
    email = request.args.get('email')
    verified = request.args.get('verified')
    
    print(f"\n🔐 Reset Password Route:")
    print(f"   Email: {email}")
    print(f"   Verified: {verified}")
    print(f"   Method: {request.method}")
    
    if not email or verified != 'True':
        flash("Invalid request. Please start the password reset process again.", "danger")
        return redirect(url_for('forgot_password'))
    
    if request.method == 'POST':
        new_password = request.form.get('new_password', '').strip()
        confirm_password = request.form.get('confirm_password', '').strip()
        
        print(f"   New Password Length: {len(new_password)}")
        print(f"   Passwords Match: {new_password == confirm_password}")
        
        # Validate passwords
        if len(new_password) < 6:
            flash("Password must be at least 6 characters long.", "danger")
            return render_template("login.html", auth_step='reset', auth_email=email, open_login_modal=True)
        
        if new_password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("login.html", auth_step='reset', auth_email=email, open_login_modal=True)
        
        # Get user by email
        cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cur.execute("SELECT id FROM users WHERE email=%s AND is_active=1", (email,))
        user = cur.fetchone()
        
        print(f"   User Found: {user is not None}")
        
        if not user:
            flash("User not found.", "danger")
            cur.close()
            return redirect(url_for('forgot_password'))
        
        # Hash the new password
        hashed_password = bcrypt.generate_password_hash(new_password).decode('utf-8')
        
        # Update password
        try:
            cur.execute("UPDATE users SET password=%s WHERE id=%s", (hashed_password, user['id']))
            
            # Clean up OTP records
            cur.execute("DELETE FROM password_reset_otp WHERE email=%s", (email,))
            
            mysql.connection.commit()
            cur.close()
            
            print(f"✅ Password updated successfully for user ID: {user['id']}")
            flash("✅ Password reset successfully! You can now login with your new password.", "success")
            return redirect(url_for('login', open=1))
        except Exception as e:
            print(f"❌ Error resetting password: {e}")
            flash("An error occurred. Please try again.", "danger")
            cur.close()
            return render_template("login.html", auth_step='reset', auth_email=email, open_login_modal=True)

    return render_template("login.html", auth_step='reset', auth_email=email, open_login_modal=True)

# ---------------------- Password Requests ----------------------
@app.route('/admin/password_requests')
@login_required
def password_requests():
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("""
        SELECT pr.id, u.email, pr.status, pr.reason, pr.created_at
        FROM password_requests pr
        JOIN users u ON pr.user_id = u.id
        ORDER BY pr.created_at DESC
    """)
    requests = cur.fetchall()
    cur.close()
    return render_template("admin_password_requests.html", requests=requests)

@app.route('/admin/approve_request/<int:request_id>')
@login_required
def approve_request(request_id):
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))
    token = secrets.token_urlsafe(32)
    cur = mysql.connection.cursor()
    cur.execute("UPDATE password_requests SET status='Approved', token=%s WHERE id=%s", (token, request_id))
    mysql.connection.commit()
    cur.execute("""
        SELECT u.email FROM password_requests pr
        JOIN users u ON pr.user_id = u.id
        WHERE pr.id=%s
    """, (request_id,))
    user = cur.fetchone()
    cur.close()
    if user:
        reset_link = url_for('reset_password', token=token, _external=True)
        msg = Message("Password Reset Approved", sender="yourgmail@gmail.com", recipients=[user[0]])
        msg.body = f"Your request has been approved. Reset password here: {reset_link}"
        mail.send(msg)
    flash("Request approved and email sent!", "success")
    return redirect(url_for('password_requests'))

@app.route('/admin/reject_request/<int:request_id>', methods=['POST'])
@login_required
def reject_request(request_id):
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))
    reason = request.form['reason']
    cur = mysql.connection.cursor()
    cur.execute("UPDATE password_requests SET status='Rejected', reason=%s WHERE id=%s", (reason, request_id))
    mysql.connection.commit()
    cur.execute("""
        SELECT u.email FROM password_requests pr
        JOIN users u ON pr.user_id = u.id
        WHERE pr.id=%s
    """, (request_id,))
    user = cur.fetchone()
    cur.close()
    if user:
        msg = Message("Password Reset Request Rejected", sender="yourgmail@gmail.com", recipients=[user[0]])
        msg.body = f"Your request was rejected. Reason: {reason}"
        mail.send(msg)
    flash("Request rejected and email sent!", "info")
    return redirect(url_for('password_requests'))

# ---------------------- Reset Password (OLD - REPLACED WITH OTP SYSTEM) ----------------------
# The old token-based reset password route has been replaced with OTP-based system
# See routes: /forgot_password, /verify_otp, /reset_password

# ---------------------- Hospital Dashboard ----------------------
@app.route('/hospital/<int:hospital_id>/dashboard')
@login_required
def hospital_dashboard(hospital_id):
    # Authorization check
    if current_user.role != "hospital":
        flash("Unauthorized!", "danger")
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Get hospital details
    cur.execute("SELECT * FROM hospital_list WHERE id=%s", (hospital_id,))
    hospital = cur.fetchone()
    
    # Get capacity information from hospital_capacity table (fetch all bed types)
    cur.execute("""
        SELECT total_beds, occupied_beds, available_beds,
               emergency_beds, emergency_occupied,
               icu_beds, icu_occupied,
               ward_beds, ward_occupied,
               ROUND((occupied_beds / total_beds) * 100, 0) AS percent
        FROM hospital_capacity
        WHERE hospital_id = %s
        ORDER BY last_updated DESC
        LIMIT 1
    """, (hospital_id,))
    cap_row = cur.fetchone()
    
    # Calculate available and percent for each bed type
    if cap_row:
        capacity = dict(cap_row)
        # ICU calculations
        capacity['icu_total'] = capacity.get('icu_beds', 0) or 0
        capacity['icu_occupied'] = capacity.get('icu_occupied', 0) or 0
        capacity['icu_available'] = max(capacity['icu_total'] - capacity['icu_occupied'], 0)
        capacity['icu_percent'] = round((capacity['icu_occupied'] / capacity['icu_total']) * 100, 0) if capacity['icu_total'] > 0 else 0
        
        # Ward calculations
        capacity['ward_total'] = capacity.get('ward_beds', 0) or 0
        capacity['ward_occupied'] = capacity.get('ward_occupied', 0) or 0
        capacity['ward_available'] = max(capacity['ward_total'] - capacity['ward_occupied'], 0)
        capacity['ward_percent'] = round((capacity['ward_occupied'] / capacity['ward_total']) * 100, 0) if capacity['ward_total'] > 0 else 0
        
        # Emergency calculations
        capacity['emergency_total'] = capacity.get('emergency_beds', 0) or 0
        capacity['emergency_occupied'] = capacity.get('emergency_occupied', 0) or 0
        capacity['emergency_available'] = max(capacity['emergency_total'] - capacity['emergency_occupied'], 0)
        capacity['emergency_percent'] = round((capacity['emergency_occupied'] / capacity['emergency_total']) * 100, 0) if capacity['emergency_total'] > 0 else 0
        
        # Add er_ aliases for template compatibility
        capacity['er_total'] = capacity['emergency_total']
        capacity['er_occupied'] = capacity['emergency_occupied']
        capacity['er_available'] = capacity['emergency_available']
        capacity['er_percent'] = capacity['emergency_percent']
    else:
        capacity = {
            "total_beds": 0,
            "occupied_beds": 0,
            "available_beds": 0,
            "percent": 0,
            "icu_total": 0,
            "icu_occupied": 0,
            "icu_available": 0,
            "icu_percent": 0,
            "ward_total": 0,
            "ward_occupied": 0,
            "ward_available": 0,
            "ward_percent": 0,
            "emergency_total": 0,
            "emergency_occupied": 0,
            "emergency_available": 0,
            "emergency_percent": 0,
            "er_total": 0,
            "er_occupied": 0,
            "er_available": 0,
            "er_percent": 0
        }
    
    # Get referral statistics
    cur.execute("""
        SELECT
          SUM(CASE WHEN hir.admitted_at IS NULL AND hir.rejected_at IS NULL AND hir.accepted_at IS NULL THEN 1 ELSE 0 END) AS incoming_count,
          SUM(CASE WHEN hir.accepted_at IS NOT NULL AND hir.admitted_at IS NULL THEN 1 ELSE 0 END) AS accepted_count,
          SUM(CASE WHEN hir.admitted_at IS NOT NULL AND hir.discharged_at IS NULL THEN 1 ELSE 0 END) AS admitted_count,
          SUM(CASE WHEN hir.discharged_at IS NOT NULL THEN 1 ELSE 0 END) AS discharged_count,
          SUM(CASE WHEN hir.rejected_at IS NOT NULL THEN 1 ELSE 0 END) AS rejected_count,
          COUNT(*) AS total_referrals
        FROM hospital_incoming_referrals hir
        WHERE hir.hospital_id = %s
    """, (hospital_id,))
    stats = cur.fetchone() or {}
    for k in ("incoming_count", "accepted_count", "admitted_count", "discharged_count", "rejected_count", "total_referrals"):
        stats[k] = int(stats.get(k, 0) or 0)
    
    # Get my referrals overview (referrals created by this hospital)
    cur.execute("""
        SELECT
          SUM(CASE WHEN LOWER(TRIM(status)) = 'pending' THEN 1 ELSE 0 END) AS pending,
          SUM(CASE WHEN LOWER(TRIM(status)) = 'assigned' THEN 1 ELSE 0 END) AS assigned,
          SUM(CASE WHEN LOWER(TRIM(status)) = 'successful' THEN 1 ELSE 0 END) AS successful,
          SUM(CASE WHEN LOWER(TRIM(status)) = 'failed' THEN 1 ELSE 0 END) AS failed,
          SUM(CASE WHEN LOWER(TRIM(status)) = 'returned' THEN 1 ELSE 0 END) AS returned
        FROM referrals
        WHERE hospital_id = %s OR created_by = %s
    """, (hospital_id, current_user.id))
    my_referrals = cur.fetchone() or {"pending": 0, "assigned": 0, "successful": 0, "failed": 0, "returned": 0}
    # Normalize values to integers and provide a total used by the template
    for k in ("pending", "assigned", "successful", "failed", "returned"):
        my_referrals[k] = int(my_referrals.get(k, 0) or 0)
    my_referrals['total'] = sum(my_referrals[k] for k in ("pending", "assigned", "successful", "failed", "returned"))
    
    # Get recent activities (last 10 activities)
    cur.execute("""
        SELECT 
            r.patient_name,
            hir.assigned_at,
            hir.accepted_at,
            hir.admitted_at,
            hir.rejected_at,
            hir.discharged_at
        FROM hospital_incoming_referrals hir
        JOIN referrals r ON hir.referral_id = r.id
        WHERE hir.hospital_id = %s
        ORDER BY COALESCE(hir.discharged_at, hir.rejected_at, hir.admitted_at, hir.accepted_at, hir.assigned_at) DESC
        LIMIT 10
    """, (hospital_id,))
    activities_raw = cur.fetchall()
    
    # Format activities for template
    recent_activities = []
    for act in activities_raw:
        if act.get('discharged_at'):
            recent_activities.append({
                'type': 'discharged',
                'description': f"Patient {act['patient_name']} was discharged",
                'created_at': act['discharged_at']
            })
        elif act.get('rejected_at'):
            recent_activities.append({
                'type': 'rejected',
                'description': f"Referral for {act['patient_name']} was rejected",
                'created_at': act['rejected_at']
            })
        elif act.get('admitted_at'):
            recent_activities.append({
                'type': 'admitted',
                'description': f"Patient {act['patient_name']} was admitted",
                'created_at': act['admitted_at']
            })
        elif act.get('accepted_at'):
            recent_activities.append({
                'type': 'accepted',
                'description': f"Referral for {act['patient_name']} was accepted",
                'created_at': act['accepted_at']
            })
        elif act.get('assigned_at'):
            recent_activities.append({
                'type': 'incoming',
                'description': f"New referral received for {act['patient_name']}",
                'created_at': act['assigned_at']
            })

    # Notifications for this hospital user (shown in the bell dropdown)
    try:
        _ensure_notifications_table(cur)
        cur.execute("""
            SELECT id, referral_id, type, title, message, is_read, created_at
            FROM notifications
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT 50
        """, (current_user.id,))
        notifications = cur.fetchall() or []

        cur.execute(
            "SELECT COUNT(*) AS unread_count FROM notifications WHERE user_id=%s AND is_read=FALSE",
            (current_user.id,)
        )
        unread_row = cur.fetchone() or {}
        unread_count = int(unread_row.get('unread_count', 0) or 0)
    except Exception:
        notifications = []
        unread_count = 0
    
    cur.close()

    return render_template(
        "hospital_dashboard.html",
        hospital=hospital,
        hospital_id=hospital_id,
        capacity=capacity,
        stats=stats,
        my_referrals=my_referrals,
        recent_activities=recent_activities,
        notifications=notifications,
        unread_count=unread_count
    )


@app.route('/hospital/<int:hospital_id>/settings')
@login_required
def hospital_settings(hospital_id):
    if not _can_access_hospital_context(hospital_id):
        flash('Unauthorized', 'danger')
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT * FROM hospital_list WHERE id = %s", (hospital_id,))
        hospital = cur.fetchone()
    finally:
        cur.close()

    return render_template(
        'hospital_settings.html',
        hospital=hospital,
        hospital_id=hospital_id
    )


@app.route('/hospital/<int:hospital_id>/report')
@login_required
def hospital_report(hospital_id):
    if not _can_access_hospital_context(hospital_id):
        flash('Unauthorized', 'danger')
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT * FROM hospital_list WHERE id = %s", (hospital_id,))
        hospital = cur.fetchone()

        # Incoming referrals report (pending/awaiting acceptance)
        cur.execute("""
            SELECT
                hir.referral_id,
                r.patient_name,
                r.chief_complaint,
                r.priority_level,
                COALESCE(rl.name, src_h.name, 'N/A') AS source_name,
                hir.assigned_at
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            LEFT JOIN rhu_list rl ON r.rhu_id = rl.id
            LEFT JOIN users src_u ON r.created_by = src_u.id
            LEFT JOIN hospital_list src_h ON src_u.hospital_id = src_h.id
            WHERE hir.hospital_id = %s
              AND hir.accepted_at IS NULL
              AND hir.rejected_at IS NULL
              AND hir.admitted_at IS NULL
            ORDER BY hir.assigned_at DESC
            LIMIT 100
        """, (hospital_id,))
        incoming_reports = cur.fetchall() or []

        # Accepted referrals report (accepted but not yet admitted/rejected)
        try:
            cur.execute("""
                SELECT
                    hir.referral_id,
                    r.patient_name,
                    r.chief_complaint,
                    r.priority_level,
                    COALESCE(rl.name, src_h.name, 'N/A') AS source_name,
                    hir.accepted_at
                FROM hospital_incoming_referrals hir
                JOIN referrals r ON hir.referral_id = r.id
                LEFT JOIN rhu_list rl ON r.rhu_id = rl.id
                LEFT JOIN users src_u ON r.created_by = src_u.id
                LEFT JOIN hospital_list src_h ON src_u.hospital_id = src_h.id
                WHERE hir.hospital_id = %s
                  AND hir.accepted_at IS NOT NULL
                  AND hir.admitted_at IS NULL
                  AND hir.rejected_at IS NULL
                  AND hir.referred_to_other_hospital_at IS NULL
                ORDER BY hir.accepted_at DESC
                LIMIT 100
            """, (hospital_id,))
        except Exception:
            cur.execute("""
                SELECT
                    hir.referral_id,
                    r.patient_name,
                    r.chief_complaint,
                    r.priority_level,
                    COALESCE(rl.name, src_h.name, 'N/A') AS source_name,
                    hir.accepted_at
                FROM hospital_incoming_referrals hir
                JOIN referrals r ON hir.referral_id = r.id
                LEFT JOIN rhu_list rl ON r.rhu_id = rl.id
                LEFT JOIN users src_u ON r.created_by = src_u.id
                LEFT JOIN hospital_list src_h ON src_u.hospital_id = src_h.id
                WHERE hir.hospital_id = %s
                  AND hir.accepted_at IS NOT NULL
                  AND hir.admitted_at IS NULL
                  AND hir.rejected_at IS NULL
                ORDER BY hir.accepted_at DESC
                LIMIT 100
            """, (hospital_id,))
        accepted_reports = cur.fetchall() or []

        # Admitted patients report
        cur.execute("""
            SELECT
                hir.referral_id,
                r.patient_name,
                r.primary_diagnosis,
                r.priority_level,
                COALESCE(rl.name, src_h.name, 'N/A') AS source_name,
                hir.admitted_at
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            LEFT JOIN rhu_list rl ON r.rhu_id = rl.id
            LEFT JOIN users src_u ON r.created_by = src_u.id
            LEFT JOIN hospital_list src_h ON src_u.hospital_id = src_h.id
            WHERE hir.hospital_id = %s
              AND hir.admitted_at IS NOT NULL
              AND hir.discharged_at IS NULL
            ORDER BY hir.admitted_at DESC
            LIMIT 100
        """, (hospital_id,))
        admitted_reports = cur.fetchall() or []

        # All incoming workflow records
        cur.execute("""
            SELECT
                hir.referral_id,
                r.patient_name,
                r.chief_complaint,
                r.priority_level,
                COALESCE(rl.name, src_h.name, 'N/A') AS source_name,
                hir.assigned_at,
                hir.accepted_at,
                hir.admitted_at,
                hir.rejected_at,
                hir.discharged_at
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            LEFT JOIN rhu_list rl ON r.rhu_id = rl.id
            LEFT JOIN users src_u ON r.created_by = src_u.id
            LEFT JOIN hospital_list src_h ON src_u.hospital_id = src_h.id
            WHERE hir.hospital_id = %s
            ORDER BY hir.assigned_at DESC
            LIMIT 200
        """, (hospital_id,))
        all_incoming_reports = cur.fetchall() or []

        # My referrals report (created by this hospital's users)
        cur.execute("""
            SELECT
                r.id,
                r.patient_name,
                r.primary_diagnosis,
                r.status,
                r.created_at,
                CONCAT(COALESCE(u.first_name, ''), ' ', COALESCE(u.last_name, '')) AS created_by_name
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.created_by IN (
                SELECT id FROM users WHERE hospital_id = %s
            )
            ORDER BY r.created_at DESC
            LIMIT 100
        """, (hospital_id,))
        my_referral_reports = cur.fetchall() or []

        # Recent discharged referrals report (aligned with discharged patients page)
        cur.execute("""
            SELECT
                hir.referral_id,
                r.patient_name,
                r.primary_diagnosis,
                COALESCE(hir.discharge_method, r.discharge_method, 'N/A') AS discharge_method,
                hir.discharged_at
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            WHERE hir.hospital_id = %s
              AND hir.discharged_at IS NOT NULL
            ORDER BY hir.discharged_at DESC
            LIMIT 30
        """, (hospital_id,))
        recent_discharged_reports = cur.fetchall() or []

        # All discharged referrals report
        cur.execute("""
            SELECT
                hir.referral_id,
                r.patient_name,
                r.primary_diagnosis,
                COALESCE(hir.discharge_method, r.discharge_method, 'N/A') AS discharge_method,
                hir.discharged_at
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            WHERE hir.hospital_id = %s
              AND hir.discharged_at IS NOT NULL
            ORDER BY hir.discharged_at DESC
            LIMIT 1000
        """, (hospital_id,))
        all_discharged_reports = cur.fetchall() or []

        # Report summary counts
        cur.execute("""
            SELECT COUNT(*) AS total
            FROM hospital_incoming_referrals hir
            WHERE hir.hospital_id = %s
              AND hir.accepted_at IS NULL
              AND hir.rejected_at IS NULL
              AND hir.admitted_at IS NULL
        """, (hospital_id,))
        incoming_total = int((cur.fetchone() or {}).get('total', 0) or 0)

        cur.execute("""
            SELECT COUNT(*) AS total
            FROM referrals r
            WHERE r.created_by IN (
                SELECT id FROM users WHERE hospital_id = %s
            )
        """, (hospital_id,))
        my_referrals_total = int((cur.fetchone() or {}).get('total', 0) or 0)

        cur.execute("""
            SELECT COUNT(*) AS total
            FROM hospital_incoming_referrals hir
            WHERE hir.hospital_id = %s
              AND hir.discharged_at IS NOT NULL
        """, (hospital_id,))
        discharged_total = int((cur.fetchone() or {}).get('total', 0) or 0)

        try:
            _ensure_notifications_table(cur)
            cur.execute("""
                SELECT id, referral_id, type, title, message, is_read, created_at
                FROM notifications
                WHERE user_id = %s AND is_read = FALSE
                ORDER BY created_at DESC
                LIMIT 50
            """, (current_user.id,))
            notifications = cur.fetchall() or []
        except Exception:
            notifications = []
    finally:
        cur.close()

    summary = {
        'incoming_total': incoming_total,
        'my_referrals_total': my_referrals_total,
        'discharged_total': discharged_total,
        'generated_at': datetime.now()
    }

    return render_template(
        'hospital_report.html',
        hospital=hospital,
        hospital_id=hospital_id,
        incoming_reports=incoming_reports,
        accepted_reports=accepted_reports,
        admitted_reports=admitted_reports,
        all_incoming_reports=all_incoming_reports,
        my_referral_reports=my_referral_reports,
        discharged_reports=all_discharged_reports,
        recent_discharged_reports=recent_discharged_reports,
        all_discharged_reports=all_discharged_reports,
        summary=summary,
        notifications=notifications
    )


@app.route('/hospital/update-profile-picture', methods=['POST'])
@login_required
def update_hospital_profile_picture():
    if current_user.role != 'hospital':
        return jsonify({'success': False, 'message': 'Unauthorized access.'}), 403

    remove_profile_picture = False
    uploaded_file = None

    if request.is_json:
        data = request.get_json(silent=True) or {}
        remove_profile_picture = bool(data.get('removeProfilePicture'))
    else:
        uploaded_file = request.files.get('profile_picture')
        remove_profile_picture = request.form.get('removeProfilePicture') == 'true'

    try:
        cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cur.execute('SELECT profile_picture FROM users WHERE id=%s', (current_user.id,))
        user_row = cur.fetchone() or {}
        current_picture = user_row.get('profile_picture')
        cur.close()

        if remove_profile_picture:
            if current_picture and isinstance(current_picture, str) and current_picture.startswith('/uploads/'):
                old_path = current_picture.lstrip('/')
                if os.path.exists(old_path):
                    try:
                        os.remove(old_path)
                    except Exception:
                        pass

            cur = mysql.connection.cursor()
            cur.execute('UPDATE users SET profile_picture=%s WHERE id=%s', (None, current_user.id))
            mysql.connection.commit()
            cur.close()
            return jsonify({'success': True, 'profile_picture_url': None})

        if not uploaded_file or not uploaded_file.filename:
            return jsonify({'success': False, 'message': 'Please select an image file.'})

        if not uploaded_file.filename.lower().endswith(('.jpg', '.jpeg', '.png', '.gif', '.webp')):
            return jsonify({'success': False, 'message': 'Unsupported image format.'})

        profile_picture_folder = os.path.join(app.config['UPLOAD_FOLDER'], 'profile_pictures')
        os.makedirs(profile_picture_folder, exist_ok=True)

        filename = secure_filename(uploaded_file.filename)
        unique_filename = f"user_{current_user.id}_{int(time.time())}_{secrets.token_hex(6)}_{filename}"
        file_path = os.path.join(profile_picture_folder, unique_filename)
        uploaded_file.save(file_path)

        if current_picture and isinstance(current_picture, str) and current_picture.startswith('/uploads/'):
            old_path = current_picture.lstrip('/')
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except Exception:
                    pass

        profile_picture_url = url_for('uploaded_file', filename=f'profile_pictures/{unique_filename}')

        cur = mysql.connection.cursor()
        cur.execute('UPDATE users SET profile_picture=%s WHERE id=%s', (profile_picture_url, current_user.id))
        mysql.connection.commit()
        cur.close()

        return jsonify({'success': True, 'profile_picture_url': profile_picture_url})
    except Exception as e:
        print('Error updating hospital profile picture:', str(e))
        return jsonify({'success': False, 'message': 'Database error occurred.'})


@app.route('/hospital/update-profile', methods=['POST'])
@login_required
def update_hospital_profile():
    if current_user.role != 'hospital':
        return jsonify({'success': False, 'message': 'Unauthorized access.'}), 403

    data = request.get_json(silent=True) or {}
    first_name = (data.get('firstName') or '').strip()
    last_name = (data.get('lastName') or '').strip()
    email = (data.get('email') or '').strip()

    if not first_name or not last_name or not email:
        return jsonify({'success': False, 'message': 'All fields are required.'}), 400

    if '@' not in email:
        return jsonify({'success': False, 'message': 'Please enter a valid email address.'}), 400

    try:
        cur = mysql.connection.cursor()
        cur.execute(
            """
            UPDATE users
            SET first_name=%s, last_name=%s, email=%s
            WHERE id=%s
            """,
            (first_name, last_name, email, current_user.id)
        )
        mysql.connection.commit()
        cur.close()

        return jsonify({
            'success': True,
            'full_name': f'{first_name} {last_name}'.strip(),
            'email': email
        })
    except Exception as e:
        print('Error updating hospital profile:', str(e))
        return jsonify({'success': False, 'message': 'Database error occurred.'}), 500


@app.route('/hospital/update-password', methods=['POST'])
@login_required
def update_hospital_password():
    if current_user.role != 'hospital':
        return jsonify({'success': False, 'message': 'Unauthorized access.'}), 403

    data = request.get_json(silent=True) or {}
    current_password = data.get('currentPassword')
    new_password = data.get('newPassword')

    if not current_password or not new_password:
        return jsonify({'success': False, 'message': 'Please fill in all password fields.'}), 400

    if len(new_password) < 8:
        return jsonify({'success': False, 'message': 'New password must be at least 8 characters.'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute('SELECT password FROM users WHERE id=%s', (current_user.id,))
    user = cur.fetchone()
    cur.close()

    if not user or not bcrypt.check_password_hash(user['password'], current_password):
        return jsonify({'success': False, 'message': 'Current password is incorrect.'}), 400

    hashed_pw = bcrypt.generate_password_hash(new_password).decode('utf-8')

    try:
        cur = mysql.connection.cursor()
        cur.execute('UPDATE users SET password=%s WHERE id=%s', (hashed_pw, current_user.id))
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True})
    except Exception as e:
        print('Error updating hospital password:', str(e))
        return jsonify({'success': False, 'message': 'Database error occurred.'}), 500


@app.route('/api/hospital/notifications')
@login_required
def api_hospital_notifications():
    """Return notifications for the currently logged-in hospital user."""
    if current_user.role != 'hospital':
        return jsonify({'error': 'unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        _ensure_notifications_table(cur)
        cur.execute("""
            SELECT id, referral_id, type, title, message, is_read, created_at
            FROM notifications
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT 50
        """, (current_user.id,))
        notifications = cur.fetchall() or []

        cur.execute("SELECT COUNT(*) AS unread_count FROM notifications WHERE user_id=%s AND is_read=FALSE", (current_user.id,))
        r = cur.fetchone() or {}
        unread_count = int(r.get('unread_count', 0) or 0)

        return jsonify({'notifications': notifications, 'unread_count': unread_count})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


# Remove old capacity field usage
def get_hospital_capacity(hospital_id):
    """
    Returns dict: { total: int, occupied: int, available: int, percent: float }
    Uses hospital_capacity table as source of truth.
    """
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    cur.execute("""
        SELECT total_beds, occupied_beds, available_beds
        FROM hospital_capacity
        WHERE hospital_id = %s
        ORDER BY last_updated DESC
        LIMIT 1
    """, (hospital_id,))
    row = cur.fetchone()
    cur.close()

    if row:
        total = row['total_beds']
        occupied = row['occupied_beds']
        available = row['available_beds']
    else:
        total, occupied, available = 0, 0, 0

    percent = round((occupied / total) * 100, 1) if total > 0 else 0.0

    return {
        "total": total,
        "occupied": occupied,
        "available": available,
        "percent": percent
    }

    # --- HOSPITAL REFERRAL FORM ---
@app.route('/hospital/<int:hospital_id>/referral_form', methods=['GET', 'POST'])
@login_required
def hospital_referral_form(hospital_id):
    if current_user.role != "hospital" or current_user.hospital_id != hospital_id:
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    if request.method == "POST":
        # Build patient_name from surname, first_name, middle_name
        surname = request.form.get("surname", "").strip()
        first_name = request.form.get("first_name", "").strip()
        middle_name = request.form.get("middle_name", "").strip()
        suffix = request.form.get("suffix", "").strip()
        
        # Handle "Other" for suffix
        suffix_other = ""
        if suffix == "Other":
            suffix_other = request.form.get("suffix_other_text", "").strip()
            if not suffix_other:
                suffix_other = ""
                suffix = "Other"
        
        patient_name = f"{surname}, {first_name} {middle_name}".strip()

        chief_complaint = request.form.get("chief_complaint", "").strip()
        primary_diagnosis = request.form.get("primary_diagnosis", "").strip()
        
        # Handle primary_diagnosis "Other" with specific text
        primary_diagnosis_other = ""
        if primary_diagnosis == "Other":
            primary_diagnosis_other = request.form.get("primary_diagnosis_other", "").strip()
            # If user specified something, use that; otherwise keep "Other"
            if primary_diagnosis_other:
                primary_diagnosis = primary_diagnosis_other

        if not surname or not first_name or not chief_complaint or not primary_diagnosis:
            flash("Please fill in the required patient and clinical fields.", "danger")
            return redirect(url_for("hospital_referral_form", hospital_id=hospital_id))

        # read priority_level (require it, do not silently default to 'good')
        priority_level = request.form.get("priority_level")
        if priority_level:
            priority_level = priority_level.strip().lower()
        # If no valid priority was provided, reject and ask user to select
        if priority_level not in ("good", "serious", "critical"):
            flash("Please select a priority level (Good / Serious / Critical).", "danger")
            return redirect(url_for("hospital_referral_form", hospital_id=hospital_id))
        # debug log
        print("DEBUG: received priority_level =", priority_level)

        # Get all form fields
        email = current_user.email
        navigator_name = request.form.get("navigator_name", "")
        
        # Get gender and handle "Other"
        gender = request.form.get("gender", "")
        gender_other = ""
        if gender == "Other":
            gender_other = request.form.get("gender_other_text", "").strip()
            gender = gender_other if gender_other else "Other"
        
        birthdate = request.form.get("birthdate", "")
        age = request.form.get("age", "")
        
        # Get civil_status and handle "Other"
        civil_status = request.form.get("civil_status", "")
        civil_status_other = ""
        if civil_status == "Other":
            civil_status_other = request.form.get("civil_status_other_text", "").strip()
            civil_status = civil_status_other if civil_status_other else "Other"
        
        # Get education and handle "Other"
        education = request.form.get("education", "")
        education_other = ""
        if education == "Other":
            education_other = request.form.get("education_other_text", "").strip()
            education = education_other if education_other else "Other"
        
        # Get occupation and handle "Other"
        occupation = request.form.get("occupation", "")
        occupation_other = ""
        if occupation == "Other":
            occupation_other = request.form.get("occupation_other_text", "").strip()
            occupation = occupation_other if occupation_other else "Other"
        
        present_address = request.form.get("present_address", "")
        province = request.form.get("province", "")
        municipality = request.form.get("municipality", "")
        barangay = request.form.get("barangay", "")
        street_address = request.form.get("street_address", "")
        patient_contact = request.form.get("patient_contact", "")
        
        # Special categories checkboxes
        special_categories_list = request.form.getlist("special_categories")
        # Handle "Other" for special categories
        if "Other" in special_categories_list:
            category_other_text = request.form.get("category_other_text", "").strip()
            if category_other_text:
                special_categories_list.remove("Other")
                special_categories_list.append(category_other_text)
        special_categories = ", ".join(special_categories_list) if special_categories_list else ""
        
        source_info_name = request.form.get("source_info_name", "")
        relationship = request.form.get("relationship", "")
        complaint_duration = request.form.get("complaint_duration", "")
        history_illness = request.form.get("history_illness", "")
        
        # DEBUG
        print(f"DEBUG complaint_duration: {complaint_duration}")
        print(f"DEBUG history_illness: {history_illness}")
        
        # Handle complaint_duration "Other" with specific text
        complaint_duration_other = ""
        if complaint_duration == "Other":
            complaint_duration_other = request.form.get("complaint_duration_other", "").strip()
            # If user specified something, use that; otherwise keep "Other"
            # DO NOT replace complaint_duration - keep it as "Other" and store the custom text separately
            if not complaint_duration_other:
                complaint_duration_other = ""
        
        # Past medical history checkboxes
        past_medical_list = request.form.getlist("past_medical_history")
        # Handle "Other" for past medical history
        past_medical_history_other = ""
        if "Other" in past_medical_list:
            past_medical_history_other = request.form.get("other_medical_text", "").strip()
        past_medical_history = ", ".join(past_medical_list) if past_medical_list else ""
        
        family_history = request.form.get("family_history", "")
        medications = request.form.get("medications", "")
        
        # Allergies dropdown and handle "Other" or "Food" with specific details
        allergies = request.form.get("allergies", "")
        allergy_other = ""
        # If "Other" is selected, get the specific allergy text
        if allergies == "Other":
            allergy_other = request.form.get("allergy_other_text", "").strip()
            # Store "Other" in allergies, and custom text in allergy_other
            # allergies stays as "Other" for consistency with display logic
        # If "Food" is selected, get the specific food allergy text
        elif allergies == "Food":
            allergy_other = request.form.get("allergy_food_text", "").strip()
            # Store "Food" in allergies, and specific food type in allergy_other
        
        secondary_diagnosis = request.form.get("secondary_diagnosis", "")
        # Handle secondary_diagnosis "Other" with specific text
        secondary_diagnosis_other = ""
        if secondary_diagnosis == "Other":
            secondary_diagnosis_other = request.form.get("secondary_diagnosis_other", "").strip()
            # If user specified something, use that; otherwise keep "Other"
            if secondary_diagnosis_other:
                secondary_diagnosis = secondary_diagnosis_other
        
        icd_code = request.form.get("icd_code", "")
        clinical_findings = request.form.get("clinical_findings", "")
        
        # PhilHealth fields
        philhealth = request.form.get("philhealth", "")
        # Get ALL checked contribution_status checkboxes (multiple selections possible)
        philhealth_status_list = request.form.getlist("contribution_status")
        philhealth_status = ", ".join(philhealth_status_list) if philhealth_status_list else ""
        
        # Handle PhilHealth "Other" with specific text
        philhealth_other = ""
        if "Other" in philhealth_status_list:
            philhealth_other = request.form.get("philhealth_other_text", "").strip()
        
        # Other Insurance fields
        other_insurance = request.form.get("other_insurance", "")
        # Get ALL checked insurance_status checkboxes
        insurance_status_list = request.form.getlist("insurance_status")
        # Convert to JSON array for storage
        import json
        insurance_status = json.dumps(insurance_status_list) if insurance_status_list else None
        
        # Handle Other Insurance "Other" with specific text
        other_insurance_other = ""
        if "Other" in insurance_status_list:
            other_insurance_other = request.form.get("other_insurance_other_text", "").strip()
        
        # Urgent Case field - Get ALL checked urgent_case checkboxes
        urgent_case_list = request.form.getlist("urgent_case")
        # Convert to JSON array for storage
        urgent_case = json.dumps(urgent_case_list) if urgent_case_list else None
        
        # Handle Urgent Case "Other" with specific text
        urgent_case_other = ""
        if "Other" in urgent_case_list:
            urgent_case_other = request.form.get("urgent_case_other_text", "").strip()
        
        blood_pressure = request.form.get("blood_pressure", "")
        heart_rate = request.form.get("heart_rate", "")
        respiratory_rate = request.form.get("respiratory_rate", "")
        temperature = request.form.get("temperature", "")
        oxygen_saturation = request.form.get("oxygen_saturation", "")
        height = request.form.get("height", "")
        weight = request.form.get("weight", "")
        bmi = request.form.get("bmi", "")
        ward_specify = request.form.get("ward_specify", "")
        additional_notes = request.form.get("additional_notes", "")
        
        # Assessment fields - convert to JSON since database expects JSON
        loc_value = request.form.get("loc", "")
        loc = json.dumps([loc_value]) if loc_value else None
        loc_other = ""
        if loc_value == "Other":
            loc_other = request.form.get("loc_other_text", "").strip()
        
        # Skin and Extremities checkboxes - convert to JSON
        skin_list = request.form.getlist("skin")
        extremities_list = request.form.getlist("extremities")
        skin_extremities_list = request.form.getlist("skin_extremities")
        combined_skin_extremities = skin_list + extremities_list + skin_extremities_list
        skin = json.dumps(combined_skin_extremities) if combined_skin_extremities else None
        # Capture "Other" free text for skin/extremities.
        # Prefer explicit skin_extremities_others_text when provided, otherwise
        # fall back to the general extremities_findings textarea (user may type there).
        extremities_other = request.form.get("skin_extremities_others_text", "").strip()
        if not extremities_other:
            extremities_other = request.form.get("extremities_findings", "").strip()
        # If user provided a free-text finding but did not select 'Others', add a marker
        # so the display logic can substitute the custom text.
        if extremities_other and "Others" not in combined_skin_extremities:
            combined_skin_extremities.append("Others")
            skin = json.dumps(combined_skin_extremities) if combined_skin_extremities else None
        
        # Physician Recommendations checkboxes - convert to JSON
        recommendation_list = request.form.getlist("recommendation")
        recommendation = json.dumps(recommendation_list) if recommendation_list else None
        recommendation_other = ""
        if "Other" in recommendation_list:
            recommendation_other = request.form.get("recommendation_other_text", "").strip()
        
        # Setup Required checkboxes - convert to JSON
        setup_required_list = request.form.getlist("setup_required")
        setup_required = json.dumps(setup_required_list) if setup_required_list else None
        setup_required_other = ""
        if "Other" in setup_required_list:
            setup_required_other = request.form.get("setup_other_text", "").strip()
        
        # Attachments - handle file uploads
        uploaded_files = request.files.getlist("attachments[]")
        attachment_filenames = []
        if uploaded_files and uploaded_files[0].filename != '':
            for file in uploaded_files:
                if file and file.filename != '':
                    filename = secure_filename(file.filename)
                    filepath = os.path.join("static/uploads", filename)
                    file.save(filepath)
                    attachment_filenames.append(filename)
        
        # Log attachments for debugging
        if attachment_filenames:
            app.logger.info(f"[Attachments] Hospital referral uploaded files by user {getattr(current_user, 'id', 'unknown')}: {attachment_filenames}")
        else:
            app.logger.info(f"[Attachments] Hospital referral received no files from user {getattr(current_user, 'id', 'unknown')}")

        attachments = json.dumps(attachment_filenames) if attachment_filenames else None

        cur = mysql.connection.cursor()
        # Insert into referrals table
        cur.execute("""
            INSERT INTO referrals (patient_name, surname, first_name, middle_name, suffix, suffix_other, chief_complaint, primary_diagnosis, primary_diagnosis_other, secondary_diagnosis, secondary_diagnosis_other,
                                 complaint_duration, complaint_duration_other, history_illness, past_medical_history, past_medical_history_other, family_history, medications, allergies, allergy_other,
                                 status, hospital_id, created_by, priority_level,
                                 gender, gender_other, age, birthdate, civil_status, civil_status_other, education, education_other, occupation, occupation_other, 
                                 province, municipality, barangay, street_address, patient_contact, source_info_name, relationship, present_address, email, special_categories,
                                 icd_code, clinical_findings, philhealth, philhealth_status, philhealth_other, other_insurance, insurance_status, other_insurance_other, urgent_case, urgent_case_other,
                                 blood_pressure, heart_rate, respiratory_rate, temperature, oxygen_saturation, height, weight, bmi, ward_specify, additional_notes,
                                 loc, loc_other, skin, extremities_other, recommendation, recommendation_other, setup_required, setup_required_other, attachments)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (patient_name, surname, first_name, middle_name, suffix, suffix_other, chief_complaint, primary_diagnosis, primary_diagnosis_other, secondary_diagnosis, secondary_diagnosis_other,
              complaint_duration, complaint_duration_other, history_illness, past_medical_history, past_medical_history_other, family_history, medications, allergies, allergy_other,
              'pending', hospital_id, current_user.id, priority_level,
              gender, gender_other, int(age) if age else None, birthdate if birthdate else None, civil_status, civil_status_other, education, education_other, occupation, occupation_other, 
              province, municipality, barangay, street_address, patient_contact, source_info_name, relationship, present_address, email, special_categories,
              icd_code, clinical_findings, philhealth, philhealth_status, philhealth_other, other_insurance, insurance_status, other_insurance_other, urgent_case, urgent_case_other,
              blood_pressure, heart_rate, respiratory_rate, temperature, oxygen_saturation, height, weight, bmi, ward_specify, additional_notes,
              loc, loc_other, skin, extremities_other, recommendation, recommendation_other, setup_required, setup_required_other, attachments))
        mysql.connection.commit()
        cur.close()
        return redirect(url_for('hospital_referral_form', hospital_id=hospital_id, submitted=1))

    # Fetch hospital info for sidebar
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("SELECT * FROM hospital_list WHERE id = %s", (hospital_id,))
    hospital = cur.fetchone()
    cur.close()

    return render_template("hospital_referral_form.html", hospital=hospital, hospital_id=hospital_id)

# --- HOSPITAL MY REFERRALS ---
@app.route('/hospital/my_referrals')
@login_required
def hospital_my_referrals():
    if current_user.role != 'hospital':
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    status = request.args.get('status')
    if status:
        status = status.strip().lower()

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Show referrals created by users belonging to this hospital.
    # Ownership is based on the creator's hospital_id so RHU-originated referrals assigned
    # to this hospital do NOT appear in the 'My Referrals' list.
    sql = """
        SELECT r.*, CONCAT(u.first_name, ' ', u.last_name) AS user_name
        FROM referrals r
        LEFT JOIN users u ON r.created_by = u.id
        WHERE r.created_by IN (
            SELECT id FROM users WHERE hospital_id = %s
        )
    """
    params = [getattr(current_user, 'hospital_id', None)]

    if status and status != 'all':
        if status == 'failed':
            sql += " AND LOWER(TRIM(COALESCE(r.status, ''))) IN ('failed', 'cancelled')"
        else:
            sql += " AND LOWER(TRIM(COALESCE(r.status, ''))) = %s"
            params.append(status)

    sql += " ORDER BY r.created_at DESC"
    cur.execute(sql, tuple(params))
    referrals = cur.fetchall()

    # Debug: print all referrals with their status
    print(f"\n=== DEBUG hospital_my_referrals ===")
    print(f"Filter status: {status}")
    print(f"Total referrals found: {len(referrals)}")
    
    # Normalize status values so template logic works reliably
    for r in referrals:
        r_status = r.get('status') or ''
        original_status = r_status
        r['status'] = r_status.strip().lower()
        print(f"Referral ID {r.get('id')}: Original='{original_status}' -> Normalized='{r['status']}' | Return Reason: {r.get('return_reason')}")

    # Fetch hospital info for sidebar
    cur.execute("SELECT * FROM hospital_list WHERE id = %s", (getattr(current_user, "hospital_id", None),))
    hospital = cur.fetchone()
    
    cur.close()
    return render_template('hospital_my_referrals.html',
                           referrals=referrals,
                           hospital=hospital,
                           hospital_id=getattr(current_user, "hospital_id", None),
                           status=status)


@app.route('/hospital/my_referrals_rows')
@login_required
def hospital_my_referrals_rows():
    """Lightweight HTML fragment used for polling Hospital My Referrals without reloading the full page."""
    if current_user.role != 'hospital':
        return jsonify({'error': 'unauthorized'}), 403

    status = request.args.get('status')
    if status:
        status = status.strip().lower()

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    try:
        sql = """
            SELECT r.*, CONCAT(u.first_name, ' ', u.last_name) AS user_name
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.created_by IN (
                SELECT id FROM users WHERE hospital_id = %s
            )
        """
        params = [getattr(current_user, 'hospital_id', None)]

        if status and status != 'all':
            if status == 'failed':
                sql += " AND LOWER(TRIM(COALESCE(r.status, ''))) IN ('failed', 'cancelled')"
            else:
                sql += " AND LOWER(TRIM(COALESCE(r.status, ''))) = %s"
                params.append(status)

        sql += " ORDER BY r.created_at DESC"
        cur.execute(sql, tuple(params))
        referrals = cur.fetchall() or []

        for r in referrals:
            r_status = r.get('status') or ''
            r['status'] = r_status.strip().lower()

        resp = make_response(render_template(
            '_hospital_my_referrals_tbody.html',
            referrals=referrals,
            status=status,
        ))
        resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        resp.headers['Pragma'] = 'no-cache'
        return resp
    finally:
        cur.close()


@app.route('/hospital/my_referrals/<int:id>/cancel')
@login_required
def hospital_cancel_referral(id):
    if current_user.role != 'hospital':
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    hospital_id = getattr(current_user, 'hospital_id', None)
    if not hospital_id:
        flash("Hospital account is not linked to a hospital record.", "danger")
        return redirect(url_for('hospital_my_referrals', status='failed'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT r.id
            FROM referrals r
            WHERE r.id = %s
              AND r.created_by IN (
                  SELECT id FROM users WHERE hospital_id = %s
              )
        """, (id, hospital_id))
        referral = cur.fetchone()

        if not referral:
            flash("Referral not found or unauthorized.", "danger")
            return redirect(url_for('hospital_my_referrals', status='failed'))

        cur.execute("UPDATE referrals SET status = %s WHERE id = %s", ('cancelled', id))
        mysql.connection.commit()
        flash("Referral cancelled successfully.", "success")
        return redirect(url_for('hospital_my_referrals', status='failed'))
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Failed to cancel referral: {e}", "danger")
        return redirect(url_for('hospital_my_referrals', status='failed'))
    finally:
        cur.close()

def _can_access_hospital_context(hospital_id):
    role = getattr(current_user, 'role', None)
    if role == 'admin':
        return True

    try:
        hospital_id = int(hospital_id)
    except Exception:
        return False

    return role == 'hospital' and getattr(current_user, 'hospital_id', None) == hospital_id


def _redirect_hospital_incoming(hospital_id, **kwargs):
    if request.args.get('embed') == '1' or request.form.get('embed') == '1':
        kwargs['embed'] = '1'
    return redirect(url_for('hospital_incoming', hospital_id=hospital_id, **kwargs))


def _redirect_hospital_discharged(hospital_id, **kwargs):
    if request.args.get('embed') == '1' or request.form.get('embed') == '1':
        kwargs['embed'] = '1'
    return redirect(url_for('hospital_discharged_patients', hospital_id=hospital_id, **kwargs))


@app.route("/hospital/<int:hospital_id>/incoming")
@login_required
def hospital_incoming(hospital_id):
    if not _can_access_hospital_context(hospital_id):
        flash('Unauthorized', 'danger')
        return redirect(url_for('login'))

    embed_mode = request.args.get('embed') == '1'
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Some DBs may have `referrals.patient_address` (newer schema). Detect once and
    # include it in SELECT lists so the UI can display the exact saved referral address.
    has_patient_address = False
    try:
        cur.execute("SELECT patient_address FROM referrals LIMIT 1")
        has_patient_address = True
    except Exception:
        has_patient_address = False

    patient_address_select = "r.patient_address, " if has_patient_address else ""

    # fetch hospital info so template can show hospital.name
    cur.execute("SELECT * FROM hospital_list WHERE id = %s", (hospital_id,))
    hospital = cur.fetchone()

    # Get bed types for this hospital (FIX: use hospital_capacity instead of hospital_bed_types)
    cur.execute("SELECT * FROM hospital_capacity WHERE hospital_id = %s", (hospital_id,))
    bed_types = cur.fetchall()

    # Incoming (pending)
    cur.execute(f"""
         SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis, r.primary_diagnosis_other,
             r.priority_level, r.status, r.created_at, l.name AS rhu_name, ref_h.name AS hospital_name,
               CONCAT(u.first_name, ' ', u.last_name) AS referred_by, hir.assigned_at,
               r.birthdate, r.civil_status, r.civil_status_other, r.education, r.occupation, r.present_address,
                             {patient_address_select}
               r.patient_contact, r.history_illness, r.allergies, r.medications, r.blood_pressure,
               r.heart_rate, r.temperature, r.respiratory_rate, r.oxygen_saturation, r.height,
               r.weight, r.bmi, r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
               r.setup_required, r.additional_notes, r.navigator_name, r.source_info_name,
               r.relationship, r.complaint_duration, r.secondary_diagnosis, r.secondary_diagnosis_other, r.other_insurance,
               r.insurance_status, r.family_history, r.past_medical_history, r.ward_specify,
               r.attachments, r.special_categories, r.gender, r.age, r.province, r.municipality,
               r.barangay, r.street_address, r.surname, r.first_name, r.middle_name, r.suffix,
               r.suffix_other, r.education_other, r.occupation_other, r.clinical_findings,
               r.extremities, r.extremities_other, r.icd_code, r.philhealth_id, r.philhealth_status, r.philhealth_other,
               r.urgent_case_other, r.loc_other, r.recommendation_other, r.setup_required_other,
               r.other_insurance_other, r.complaint_duration_other, r.allergy_other, r.past_medical_history_other
        FROM hospital_incoming_referrals hir
        JOIN referrals r ON hir.referral_id = r.id
        JOIN hospital_list h ON hir.hospital_id = h.id
        JOIN users u ON r.created_by = u.id
        LEFT JOIN rhu_list l ON r.rhu_id = l.id
        LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
        WHERE hir.hospital_id = %s AND hir.admitted_at IS NULL AND hir.rejected_at IS NULL AND hir.accepted_at IS NULL
        ORDER BY hir.assigned_at DESC
    """, (hospital_id,))
    incoming = cur.fetchall()

    # Accepted (accepted_at set, not yet admitted nor rejected, and not referred to other hospital)
    # Check if column exists first
    try:
                cur.execute(f"""
                 SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis, r.primary_diagnosis_other,
                     r.priority_level, r.status, r.created_at, hir.accepted_at, l.name AS rhu_name, ref_h.name AS hospital_name,
                   CONCAT(u.first_name, ' ', u.last_name) AS referred_by,
                   hir.driver_id, da.status AS driver_status,
                   r.birthdate, r.civil_status, r.civil_status_other, r.education, r.occupation, r.present_address,
                                     {patient_address_select}
                   r.patient_contact, r.history_illness, r.allergies, r.medications, r.blood_pressure,
                   r.heart_rate, r.temperature, r.respiratory_rate, r.oxygen_saturation, r.height,
                   r.weight, r.bmi, r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
                   r.setup_required, r.additional_notes, r.navigator_name, r.source_info_name,
                   r.relationship, r.complaint_duration, r.secondary_diagnosis, r.secondary_diagnosis_other, r.other_insurance,
                   r.insurance_status, r.family_history, r.past_medical_history, r.ward_specify,
                   r.attachments, r.special_categories, r.gender, r.age, r.province, r.municipality,
                   r.barangay, r.street_address, r.surname, r.first_name, r.middle_name, r.suffix,
                   r.suffix_other, r.education_other, r.occupation_other, r.clinical_findings,
                   r.extremities, r.extremities_other, r.icd_code, r.philhealth_id, r.philhealth_status, r.philhealth_other,
                   r.urgent_case_other, r.loc_other, r.recommendation_other, r.setup_required_other,
                   r.other_insurance_other, r.complaint_duration_other, r.allergy_other, r.past_medical_history_other
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            LEFT JOIN rhu_list l ON r.rhu_id = l.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            LEFT JOIN driver_assignments da ON hir.driver_id = da.driver_id AND da.referral_id = hir.referral_id
            WHERE hir.hospital_id = %s AND hir.accepted_at IS NOT NULL AND hir.admitted_at IS NULL AND hir.rejected_at IS NULL AND hir.referred_to_other_hospital_at IS NULL
            ORDER BY hir.accepted_at DESC
        """, (hospital_id,))
    except Exception:
        # Column doesn't exist yet, use query without it
        cur.execute(f"""
            SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                   r.priority_level, r.status, r.created_at, hir.accepted_at, l.name AS rhu_name, ref_h.name AS hospital_name,
                   CONCAT(u.first_name, ' ', u.last_name) AS referred_by,
                   hir.driver_id, da.status AS driver_status,
                   r.birthdate, r.civil_status, r.education, r.occupation, r.present_address,
                   {patient_address_select}
                   r.patient_contact, r.history_illness, r.allergies, r.medications, r.blood_pressure,
                   r.heart_rate, r.temperature, r.respiratory_rate, r.oxygen_saturation, r.height,
                   r.weight, r.bmi, r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
                   r.setup_required, r.additional_notes, r.navigator_name, r.source_info_name,
                   r.relationship, r.complaint_duration, r.secondary_diagnosis, r.other_insurance,
                   r.insurance_status, r.family_history, r.past_medical_history, r.ward_specify,
                   r.attachments, r.special_categories, r.gender, r.age, r.province, r.municipality,
                   r.barangay, r.street_address, r.surname, r.first_name, r.middle_name, r.suffix,
                   r.suffix_other, r.education_other, r.occupation_other, r.clinical_findings,
                   r.extremities, r.extremities_other, r.icd_code, r.philhealth_id, r.philhealth_status, r.philhealth_other,
                   r.urgent_case_other, r.loc_other, r.recommendation_other, r.setup_required_other,
                   r.other_insurance_other, r.complaint_duration_other, r.allergy_other, r.past_medical_history_other
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            LEFT JOIN rhu_list l ON r.rhu_id = l.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            LEFT JOIN driver_assignments da ON hir.driver_id = da.driver_id AND da.referral_id = hir.referral_id
            WHERE hir.hospital_id = %s AND hir.accepted_at IS NOT NULL AND hir.admitted_at IS NULL AND hir.rejected_at IS NULL
            ORDER BY hir.accepted_at DESC
        """, (hospital_id,))
    accepted = cur.fetchall()

    # Admitted
    cur.execute(f"""
         SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis, r.primary_diagnosis_other,
             r.priority_level, r.bed_type, l.name AS rhu_name, ref_h.name AS hospital_name, CONCAT(u.first_name, ' ', u.last_name) AS referred_by,
               r.created_at, hir.accepted_at, hir.admitted_at,
               r.birthdate, r.civil_status, r.civil_status_other, r.education, r.occupation, r.present_address,
                             {patient_address_select}
               r.patient_contact, r.history_illness, r.allergies, r.medications, r.blood_pressure,
               r.heart_rate, r.temperature, r.respiratory_rate, r.oxygen_saturation, r.height,
               r.weight, r.bmi, r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
               r.setup_required, r.additional_notes, r.navigator_name, r.source_info_name,
               r.relationship, r.complaint_duration, r.secondary_diagnosis, r.secondary_diagnosis_other, r.other_insurance,
               r.insurance_status, r.family_history, r.past_medical_history, r.ward_specify,
               r.attachments, r.special_categories, r.gender, r.age, r.province, r.municipality,
               r.barangay, r.street_address, r.surname, r.first_name, r.middle_name, r.suffix,
               r.suffix_other, r.education_other, r.occupation_other, r.clinical_findings,
               r.extremities, r.extremities_other, r.icd_code, r.philhealth_id, r.philhealth_status, r.philhealth_other,
               r.urgent_case_other, r.loc_other, r.recommendation_other, r.setup_required_other,
               r.other_insurance_other, r.complaint_duration_other, r.allergy_other, r.past_medical_history_other
        FROM hospital_incoming_referrals hir
        JOIN referrals r ON hir.referral_id = r.id
        JOIN users u ON r.created_by = u.id
        LEFT JOIN rhu_list l ON r.rhu_id = l.id 
        LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
        WHERE hir.hospital_id = %s AND hir.admitted_at IS NOT NULL AND hir.discharged_at IS NULL
        ORDER BY hir.admitted_at DESC
    """, (hospital_id,))
    admitted = cur.fetchall()
 
    # Rejected
    cur.execute("""
        SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
               r.priority_level, l.name AS rhu_name, ref_h.name AS hospital_name, CONCAT(u.first_name, ' ', u.last_name) AS referred_by,
               hir.rejected_at, hir.rejection_reason
        FROM hospital_incoming_referrals hir
        JOIN referrals r ON hir.referral_id = r.id
        JOIN users u ON r.created_by = u.id
        LEFT JOIN rhu_list l ON r.rhu_id = l.id
        LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
        WHERE hir.hospital_id = %s AND hir.rejected_at IS NOT NULL
        ORDER BY hir.rejected_at DESC
    """, (hospital_id,))
    rejected = cur.fetchall()

    # All referrals for the "Show All" tab
    # Check if column exists first
    try:
        cur.execute(f"""
            SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                   r.priority_level, r.bed_type, l.name AS rhu_name, ref_h.name AS hospital_name, CONCAT(u.first_name, ' ', u.last_name) AS referred_by,
                   r.created_at, hir.assigned_at, hir.admitted_at, hir.rejected_at, hir.accepted_at,
                   hir.discharged_at, hir.rejection_reason, hir.referred_to_other_hospital_at,
                   r.birthdate, r.civil_status, r.education, r.occupation, r.present_address,
                   {patient_address_select}
                   r.patient_contact, r.history_illness, r.allergies, r.medications, r.blood_pressure,
                   r.heart_rate, r.temperature, r.respiratory_rate, r.oxygen_saturation, r.height,
                   r.weight, r.bmi, r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
                   r.setup_required, r.additional_notes, r.navigator_name, r.source_info_name,
                   r.relationship, r.complaint_duration, r.secondary_diagnosis, r.other_insurance,
                   r.insurance_status, r.family_history, r.past_medical_history, r.ward_specify,
                   r.attachments, r.special_categories, r.gender, r.age, r.province, r.municipality,
                   r.barangay, r.street_address, r.surname, r.first_name, r.middle_name, r.suffix,
                   r.suffix_other, r.education_other, r.occupation_other, r.clinical_findings,
                   r.extremities, r.extremities_other, r.icd_code, r.philhealth_id, r.philhealth_status, r.philhealth_other,
                   r.urgent_case_other, r.loc_other, r.recommendation_other, r.setup_required_other,
                   r.other_insurance_other, r.complaint_duration_other, r.allergy_other, r.past_medical_history_other
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            LEFT JOIN rhu_list l ON r.rhu_id = l.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            WHERE hir.hospital_id = %s
            ORDER BY hir.assigned_at DESC
        """, (hospital_id,))
    except Exception:
        # Column doesn't exist yet, use query without it
        cur.execute(f"""
            SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                   r.priority_level, r.bed_type, l.name AS rhu_name, ref_h.name AS hospital_name, CONCAT(u.first_name, ' ', u.last_name) AS referred_by,
                   r.created_at, hir.assigned_at, hir.admitted_at, hir.rejected_at, hir.accepted_at,
                   hir.discharged_at, hir.rejection_reason, NULL as referred_to_other_hospital_at,
                   r.birthdate, r.civil_status, r.education, r.occupation, r.present_address,
                   {patient_address_select}
                   r.patient_contact, r.history_illness, r.allergies, r.medications, r.blood_pressure,
                   r.heart_rate, r.temperature, r.respiratory_rate, r.oxygen_saturation, r.height,
                   r.weight, r.bmi, r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
                   r.setup_required, r.additional_notes, r.navigator_name, r.source_info_name,
                   r.relationship, r.complaint_duration, r.secondary_diagnosis, r.other_insurance,
                   r.insurance_status, r.family_history, r.past_medical_history, r.ward_specify,
                   r.attachments, r.special_categories, r.gender, r.age, r.province, r.municipality,
                   r.barangay, r.street_address, r.surname, r.first_name, r.middle_name, r.suffix,
                   r.suffix_other, r.education_other, r.occupation_other, r.clinical_findings,
                   r.extremities, r.extremities_other, r.icd_code, r.philhealth_id, r.philhealth_status, r.philhealth_other,
                   r.urgent_case_other, r.loc_other, r.recommendation_other, r.setup_required_other,
                   r.other_insurance_other, r.complaint_duration_other, r.allergy_other, r.past_medical_history_other
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            JOIN users u ON r.created_by = u.id
            LEFT JOIN rhu_list l ON r.rhu_id = l.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            WHERE hir.hospital_id = %s
            ORDER BY hir.assigned_at DESC
        """, (hospital_id,))
    all_referrals = cur.fetchall()

    cur.close()

    return render_template(
        "hospital_incoming.html",
        hospital=hospital,
        hospital_id=hospital_id,
        embed_mode=embed_mode,
        incoming=incoming,
        accepted=accepted,
        admitted=admitted,
        rejected=rejected,
        all_referrals=all_referrals,
        bed_types=bed_types,  # now from hospital_capacity
    )


@app.route("/hospital/<int:hospital_id>/incoming_rows")
@login_required
def hospital_incoming_rows(hospital_id):
    """Lightweight HTML fragment used for polling the Incoming tab without reloading the full page."""
    if not _can_access_hospital_context(hospital_id):
        return jsonify({'error': 'unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Detect whether referrals.patient_address exists (newer schema)
    has_patient_address = False
    try:
        cur.execute("SELECT patient_address FROM referrals LIMIT 1")
        has_patient_address = True
    except Exception:
        has_patient_address = False

    patient_address_select = "r.patient_address, " if has_patient_address else ""

    try:
        cur.execute(f"""
            SELECT hir.id, hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis, r.primary_diagnosis_other,
                r.priority_level, r.status, r.created_at, l.name AS rhu_name, ref_h.name AS hospital_name,
                  CONCAT(u.first_name, ' ', u.last_name) AS referred_by, hir.assigned_at,
                  r.birthdate, r.civil_status, r.civil_status_other, r.education, r.occupation, r.present_address,
                                {patient_address_select}
                  r.patient_contact, r.history_illness, r.allergies, r.medications, r.blood_pressure,
                  r.heart_rate, r.temperature, r.respiratory_rate, r.oxygen_saturation, r.height,
                  r.weight, r.bmi, r.philhealth, r.urgent_case, r.loc, r.skin, r.recommendation,
                  r.setup_required, r.additional_notes, r.navigator_name, r.source_info_name,
                  r.relationship, r.complaint_duration, r.secondary_diagnosis, r.secondary_diagnosis_other, r.other_insurance,
                  r.insurance_status, r.family_history, r.past_medical_history, r.ward_specify,
                  r.attachments, r.special_categories, r.gender, r.age, r.province, r.municipality,
                  r.barangay, r.street_address, r.surname, r.first_name, r.middle_name, r.suffix,
                  r.suffix_other, r.education_other, r.occupation_other, r.clinical_findings,
                  r.extremities, r.extremities_other, r.icd_code, r.philhealth_id, r.philhealth_status, r.philhealth_other,
                  r.urgent_case_other, r.loc_other, r.recommendation_other, r.setup_required_other,
                  r.other_insurance_other, r.complaint_duration_other, r.allergy_other, r.past_medical_history_other
           FROM hospital_incoming_referrals hir
           JOIN referrals r ON hir.referral_id = r.id
           JOIN hospital_list h ON hir.hospital_id = h.id
           JOIN users u ON r.created_by = u.id
           LEFT JOIN rhu_list l ON r.rhu_id = l.id
           LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
           WHERE hir.hospital_id = %s AND hir.admitted_at IS NULL AND hir.rejected_at IS NULL AND hir.accepted_at IS NULL
           ORDER BY hir.assigned_at DESC
       """, (hospital_id,))
        incoming = cur.fetchall() or []

        resp = make_response(render_template(
            "_hospital_incoming_incoming_tbody.html",
            incoming=incoming,
        ))
        resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        resp.headers['Pragma'] = 'no-cache'
        return resp
    finally:
        cur.close()

@app.route("/hospital/<int:hospital_id>/manage_beds", methods=["GET", "POST"])
@login_required
def hospital_manage_beds(hospital_id):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Get hospital info
    cur.execute("SELECT * FROM hospital_list WHERE id = %s", (hospital_id,))
    hospital = cur.fetchone()

    # Get current bed capacity (FIX: use hospital_capacity table)
    cur.execute("""
        SELECT * FROM hospital_capacity WHERE hospital_id = %s
    """, (hospital_id,))
    capacity = cur.fetchone()

    if request.method == 'POST':
        is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

        try:
            emergency_beds = int(request.form.get('emergency_beds', 0))
            emergency_occupied = int(request.form.get('emergency_occupied', 0))
            icu_beds = int(request.form.get('icu_beds', 0))
            icu_occupied = int(request.form.get('icu_occupied', 0))
            ward_beds = int(request.form.get('ward_beds', 0))
            ward_occupied = int(request.form.get('ward_occupied', 0))
            total_beds = int(request.form.get('total_beds', 0))
            occupied_beds = int(request.form.get('occupied_beds', 0))

            # Update or insert bed capacity
            if capacity:
                cur.execute("""
                    UPDATE hospital_capacity
                    SET emergency_beds=%s, emergency_occupied=%s,
                        icu_beds=%s, icu_occupied=%s,
                        ward_beds=%s, ward_occupied=%s,
                        total_beds=%s, occupied_beds=%s
                    WHERE hospital_id=%s
                """, (emergency_beds, emergency_occupied, icu_beds, icu_occupied,
                      ward_beds, ward_occupied, total_beds, occupied_beds, hospital_id))
            else:
                cur.execute("""
                    INSERT INTO hospital_capacity (
                        hospital_id, emergency_beds, emergency_occupied,
                        icu_beds, icu_occupied, ward_beds, ward_occupied,
                        total_beds, occupied_beds
                    ) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
                """, (hospital_id, emergency_beds, emergency_occupied, icu_beds, icu_occupied,
                      ward_beds, ward_occupied, total_beds, occupied_beds))

            mysql.connection.commit()

            if is_ajax:
                return jsonify({'success': True, 'message': 'Bed capacity updated.'})

            flash("Bed capacity updated.", "success")
            return redirect(url_for('hospital_manage_beds', hospital_id=hospital_id))
        except Exception as e:
            mysql.connection.rollback()
            if is_ajax:
                return jsonify({'success': False, 'message': str(e)}), 400

            flash("Failed to update bed capacity.", "danger")
            return redirect(url_for('hospital_manage_beds', hospital_id=hospital_id))

    cur.close()
    return render_template(
        'hospital_manage_beds.html',
        hospital=hospital,
        hospital_id=hospital_id,
        capacity=capacity
    )

@app.route('/hospital/<int:hospital_id>/beds_json')
@login_required
def hospital_beds_json(hospital_id):
    if not _can_access_hospital_context(hospital_id):
        return jsonify({'error': 'unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT id, emergency_beds, emergency_occupied, icu_beds, icu_occupied,
                   ward_beds, ward_occupied, available_beds
            FROM hospital_capacity
            WHERE hospital_id = %s
            LIMIT 1
        """, (hospital_id,))
        capacity = cur.fetchone()
        cur.close()
        
        beds = []
        if capacity:
            # Transform into bed type array
            if capacity.get('emergency_beds', 0) > 0:
                beds.append({
                    'bed_type': 'Emergency Room',
                    'total_beds': capacity.get('emergency_beds', 0),
                    'occupied_beds': capacity.get('emergency_occupied', 0),
                    'available_beds': (capacity.get('emergency_beds', 0) - capacity.get('emergency_occupied', 0))
                })
            if capacity.get('icu_beds', 0) > 0:
                beds.append({
                    'bed_type': 'ICU',
                    'total_beds': capacity.get('icu_beds', 0),
                    'occupied_beds': capacity.get('icu_occupied', 0),
                    'available_beds': (capacity.get('icu_beds', 0) - capacity.get('icu_occupied', 0))
                })
            if capacity.get('ward_beds', 0) > 0:
                beds.append({
                    'bed_type': 'Ward',
                    'total_beds': capacity.get('ward_beds', 0),
                    'occupied_beds': capacity.get('ward_occupied', 0),
                    'available_beds': (capacity.get('ward_beds', 0) - capacity.get('ward_occupied', 0))
                })
        
        return jsonify({'beds': beds})
    except Exception as e:
        cur.close()
        return jsonify({'beds': [], 'message': str(e)})

# --- ACTION: ADMIT PATIENT ---
@app.route("/hospital/admit", methods=["POST"])
@login_required
def admit_patient():
    referral_id = request.form.get("referral_id")
    hospital_id = request.form.get("hospital_id") or getattr(current_user, "hospital_id", None)
    bed_type = request.form.get("bed_type")  # 'icu' or 'ward'
    notes = request.form.get("admission_notes", "")

    if getattr(current_user, 'role', None) not in ('hospital', 'admin') or not _can_access_hospital_context(hospital_id):
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    if not referral_id or not hospital_id or bed_type not in ("icu", "ward"):
        flash("Missing data for admission.", "danger")
        return _redirect_hospital_incoming(hospital_id or 0, tab="accepted")

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    admitted_ok = False
    admitted_patient_name = None
    try:
        # Best-effort: fetch patient name for success modal
        try:
            cur.execute("SELECT patient_name FROM referrals WHERE id=%s", (referral_id,))
            row = cur.fetchone() or {}
            admitted_patient_name = row.get('patient_name') if isinstance(row, dict) else (row[0] if row else None)
        except Exception:
            admitted_patient_name = None

        # Mark admitted (try to save bed_type into hospital_incoming_referrals)
        try:
            cur.execute("""
                UPDATE hospital_incoming_referrals
                SET admitted_at = NOW(), admitted_by = %s, admission_notes = %s, bed_type = %s
                WHERE referral_id = %s AND hospital_id = %s
            """, (current_user.id, notes, bed_type, referral_id, hospital_id))
        except Exception:
            # fallback if hospital_incoming_referrals.bed_type does not exist
            cur.execute("""
                UPDATE hospital_incoming_referrals
                SET admitted_at = NOW(), admitted_by = %s, admission_notes = %s
                WHERE referral_id = %s AND hospital_id = %s
            """, (current_user.id, notes, referral_id, hospital_id))
 
        # Update referrals status
        # try to persist bed_type to referrals if column exists, otherwise just update status
        try:
            cur.execute("UPDATE referrals SET status = %s, bed_type = %s WHERE id = %s", ('successful', bed_type, referral_id))
        except Exception:
            cur.execute("UPDATE referrals SET status = %s WHERE id = %s", ('successful', referral_id))

        # Update bed counts
        cur.execute("""
            SELECT id FROM hospital_capacity
            WHERE hospital_id = %s
            ORDER BY last_updated DESC
            LIMIT 1
        """, (hospital_id,))
        cap = cur.fetchone()
        if cap and cap.get("id"):
            # Decrement emergency_occupied (min 0)
            cur.execute("""
                UPDATE hospital_capacity
                SET emergency_occupied = GREATEST(COALESCE(emergency_occupied,0) - 1, 0),
                    last_updated = NOW()
                WHERE id = %s
            """, (cap["id"],))
            # Increment selected bed type
            if bed_type == "icu":
                cur.execute("""
                    UPDATE hospital_capacity
                    SET icu_occupied = COALESCE(icu_occupied,0) + 1,
                        last_updated = NOW()
                    WHERE id = %s
                """, (cap["id"],))
            elif bed_type == "ward":
                cur.execute("""
                    UPDATE hospital_capacity
                    SET ward_occupied = COALESCE(ward_occupied,0) + 1,
                        last_updated = NOW()
                    WHERE id = %s
                """, (cap["id"],))
        mysql.connection.commit()
        flash("Patient admitted and bed updated.", "success")
        admitted_ok = True
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error admitting patient: {str(e)}", "danger")
    finally:
        cur.close()

    if admitted_ok:
        return _redirect_hospital_incoming(
            hospital_id,
            referral_id=referral_id,
            bed_type=bed_type,
            patient=(admitted_patient_name or '')
        )

    return _redirect_hospital_incoming(hospital_id)


# --- ACTION: REJECT REF8ERRAL ---
@app.route("/hospital/reject", methods=["POST"])
@login_required
def reject_referral():
    referral_id = request.form.get("referral_id")
    hospital_id = request.form.get("hospital_id") or getattr(current_user, "hospital_id", None)
    reason = request.form.get("rejection_reason", "No reason provided")

    if not referral_id or not hospital_id:
        flash("Missing referral or hospital id.", "danger")
        return redirect(request.referrer or url_for("hospital_dashboard", hospital_id=hospital_id or 0))

    try:
        cur = mysql.connection.cursor()

        # 1) Update referrals for LGU dashboard
        cur.execute("""
            UPDATE referrals
            SET status = 'failed', rejection_reason = %s
            WHERE id = %s
        """, (reason, referral_id))

        # 2) update hospital incoming referrals
        cur.execute("""
            UPDATE hospital_incoming_referrals
            SET rejected_at = NOW(),
                rejected_by = %s,
                rejection_reason = %s
            WHERE referral_id = %s AND hospital_id = %s
        """, (current_user.id, reason, referral_id, hospital_id))

        mysql.connection.commit()
        flash("Referral rejected successfully!", "danger")
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error rejecting referral: {str(e)}", "danger")
    finally:
        cur.close()

    return redirect(url_for("hospital_dashboard", hospital_id=hospital_id))


def get_hospital_capacity(hospital_id):
    """
    Returns dict: { total: int, occupied: int, available: int, percent: float }
    occupied = count of hospital_incoming_referrals where hospital_id AND admitted_at IS NOT NULL
    """
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # total capacity
    cur.execute("SELECT capacity FROM hospital_list WHERE id = %s", (hospital_id,))
    row = cur.fetchone()
    total = row["capacity"] if row and row.get("capacity") is not None else 0

    # occupied beds (admitted_at not null)
    cur.execute("""
        SELECT COUNT(*) AS occupied
        FROM hospital_incoming_referrals
        WHERE hospital_id = %s AND admitted_at IS NOT NULL
    """, (hospital_id,))
    r = cur.fetchone()
    occupied = int(r["occupied"]) if r else 0

    cur.close()

    available = max(total - occupied, 0)
    percent = round((occupied / total) * 100, 1) if total > 0 else 0.0

    return {"total": total, "occupied": occupied, "available": available, "percent": percent}


# ---------------------- Debug Routes ----------------------
@app.route('/debug/driver_assignments')
@login_required
def debug_driver_assignments():
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Get all driver assignments
        cur.execute("SELECT * FROM driver_assignments ORDER BY assigned_at DESC LIMIT 10")
        assignments = cur.fetchall()
        
        # Get all referrals
        cur.execute("SELECT * FROM referrals ORDER BY created_at DESC LIMIT 10")
        referrals = cur.fetchall()
        
        # Get all hospital_incoming_referrals
        cur.execute("SELECT * FROM hospital_incoming_referrals ORDER BY assigned_at DESC LIMIT 10")
        incoming = cur.fetchall()
        
        return f"""
        <h2>Driver Assignments Debug</h2>
        <h3>Driver Assignments Table:</h3>
        <pre>{assignments}</pre>
        
        <h3>Referrals Table:</h3>
        <pre>{referrals}</pre>
        
        <h3>Hospital Incoming Referrals Table:</h3>
        <pre>{incoming}</pre>
        
        <h3>Current User Info:</h3>
        <pre>ID: {getattr(current_user, 'id', 'N/A')}
Role: {getattr(current_user, 'role', 'N/A')}</pre>
        """
    finally:
        cur.close()

@app.route('/debug/my_assignments')
@login_required
def debug_my_assignments():
    """Debug route to check assignments for current logged-in driver"""
    if current_user.role != 'driver':
        return f"<h2>Error: Only drivers can access this. Your role: {current_user.role}</h2>"
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Get assignments for current driver
        cur.execute("SELECT * FROM driver_assignments WHERE driver_id = %s ORDER BY assigned_at DESC", (current_user.id,))
        my_assignments = cur.fetchall()
        
        # Get driver info
        cur.execute("SELECT * FROM users WHERE id = %s", (current_user.id,))
        driver_info = cur.fetchone()
        
        return f"""
        <h2>My Driver Assignments Debug</h2>
        <h3>Driver Info:</h3>
        <pre>ID: {current_user.id}
Name: {current_user.full_name}
Role: {current_user.role}
Full Info: {driver_info}</pre>
        
        <h3>My Assignments ({len(my_assignments)} total):</h3>
        <pre>{my_assignments}</pre>
        
        <h3>Actions:</h3>
        <a href="/debug/create_test_assignment" style="background: #007bff; color: white; padding: 10px; text-decoration: none; border-radius: 5px;">Create Test Assignment</a>
        """
    finally:
        cur.close()

@app.route('/debug/create_test_assignment')
@login_required
def create_test_assignment():
    """Create a test assignment for the current driver"""
    if current_user.role != 'driver':
        return f"<h2>Error: Only drivers can access this. Your role: {current_user.role}</h2>"
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Create a test assignment
        cur.execute("""
            INSERT INTO driver_assignments 
            (driver_id, referral_id, hospital_id, patient_name, pickup_location, destination_location, priority_level, status)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 'assigned')
        """, (current_user.id, 999, 1, 'Test Patient', 'Test RHU Location', 'Test Hospital Destination', 'good'))
        
        mysql.connection.commit()
        assignment_id = cur.lastrowid
        
        return f"""
        <h2>Test Assignment Created</h2>
        <p>Created assignment ID: {assignment_id}</p>
        <p><a href="/driver/dashboard">Go to Driver Dashboard</a></p>
        <p><a href="/debug/my_assignments">Check My Assignments</a></p>
        """
    except Exception as e:
        mysql.connection.rollback()
        return f"<h2>Error creating test assignment: {e}</h2>"
    finally:
        cur.close()

# ---------------------- Driver Dashboard ----------------------
@app.route('/driver/dashboard')
@login_required
def driver_dashboard():
    if current_user.role != "driver":
        flash("Unauthorized!", "danger")
        return redirect(url_for('login'))
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Set default driver info
        driver_phone = 'N/A'
        driver_position = 'Driver'
        driver_current_status = 'active'

        # Try to load persisted availability status from users table
        try:
            cur.execute("SELECT COALESCE(driver_availability_status, 'active') AS s FROM users WHERE id=%s", (current_user.id,))
            row = cur.fetchone()
            if row and row.get('s'):
                driver_current_status = str(row.get('s')).strip().lower()
        except Exception as e:
            print(f"WARN: Could not read driver_availability_status: {str(e)}")
        
        print(f"DEBUG: Looking for assignments for driver_id: {current_user.id}")
        
        # First, let's check if there are any assignments at all for this driver
        cur.execute("SELECT COUNT(*) as count FROM driver_assignments WHERE driver_id = %s", (current_user.id,))
        total_assignments = cur.fetchone()
        print(f"DEBUG: Total assignments for driver {current_user.id}: {total_assignments['count'] if total_assignments else 0}")
        
        # Check active assignments
        cur.execute("SELECT COUNT(*) as count FROM driver_assignments WHERE driver_id = %s AND status != 'completed'", (current_user.id,))
        active_assignments = cur.fetchone()
        print(f"DEBUG: Active assignments for driver {current_user.id}: {active_assignments['count'] if active_assignments else 0}")
        
        # Get current assignment for this driver with patient and facility details
        # Query the most recent assignment that is not completed
        cur.execute("""
            SELECT da.*,
                   COALESCE(da.hospital_id, r.hospital_id) AS destination_hospital_id,
                   dest_h.name as hospital_name, dest_h.latitude as dest_lat, dest_h.longitude as dest_lng,
                   r.rhu_id, r.hospital_id as referral_hospital_id,
                   rhu.name as rhu_name, rhu.latitude as rhu_lat, rhu.longitude as rhu_lng,
                   ref_h.name as ref_hospital_name, ref_h.latitude as ref_hospital_lat, ref_h.longitude as ref_hospital_lng
            FROM driver_assignments da
            LEFT JOIN referrals r ON da.referral_id = r.id
            LEFT JOIN hospital_list dest_h ON dest_h.id = COALESCE(da.hospital_id, r.hospital_id)
            LEFT JOIN rhu_list rhu ON r.rhu_id = rhu.id
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            WHERE da.driver_id = %s AND da.status != 'completed'
            ORDER BY da.assigned_at DESC
            LIMIT 1
        """, (current_user.id,))
        assignment_raw = cur.fetchone()
        
        print(f"DEBUG: Raw assignment data: {assignment_raw}")
        
        # Format assignment for template
        current_assignment = None
        if assignment_raw:
            print(f"DEBUG: Found assignment with ID: {assignment_raw['id']}")
            print(f"DEBUG: Assignment data - patient: {assignment_raw.get('patient_name')}, pickup: {assignment_raw.get('pickup_location')}, destination: {assignment_raw.get('destination_location')}")
            
            pickup_lat = assignment_raw.get('rhu_lat') or assignment_raw.get('ref_hospital_lat') or 14.1667
            pickup_lng = assignment_raw.get('rhu_lng') or assignment_raw.get('ref_hospital_lng') or 121.2000
            
            current_assignment = {
                'id': assignment_raw['id'],
                'referral_id': assignment_raw['referral_id'],
                'status': assignment_raw['status'],
                'assigned_at': assignment_raw['assigned_at'].strftime('%Y-%m-%d %H:%M:%S') if assignment_raw['assigned_at'] else None,
                'patient': {
                    'name': assignment_raw['patient_name'],
                    'priority': assignment_raw['priority_level']
                },
                'pickupFacility': {
                    'name': assignment_raw['pickup_location'],
                    'lat': float(pickup_lat) if pickup_lat else 14.1667,
                    'lng': float(pickup_lng) if pickup_lng else 121.2000
                },
                'destinationFacility': {
                    'name': assignment_raw.get('hospital_name') or assignment_raw['destination_location'],
                    'lat': float(assignment_raw.get('dest_lat') or 14.1667),
                    'lng': float(assignment_raw.get('dest_lng') or 121.2000)
                }
            }
            print(f"DEBUG: Formatted assignment: {current_assignment}")
        else:
            print("DEBUG: No assignment found for this driver")
        
        # Get all hospitals with coordinates for map display
        cur.execute("""
            SELECT id, name, latitude, longitude, location, contact_number
            FROM hospital_list 
            ORDER BY name ASC
        """)
        hospitals = cur.fetchall()

        # Get all RHUs with coordinates for map display
        cur.execute("""
            SELECT id, name, latitude, longitude
            FROM rhu_list
            ORDER BY name ASC
        """)
        rhus = cur.fetchall()
        
        # Get driver stats
        cur.execute("""
            SELECT 
                COUNT(CASE WHEN status != 'completed' THEN 1 END) as active_assignments,
                COUNT(CASE WHEN status = 'completed' THEN 1 END) as total_completed
            FROM driver_assignments 
            WHERE driver_id = %s
        """, (current_user.id,))
        stats = cur.fetchone()
        
        # Convert to JSON for JavaScript
        import json
        # Format hospitals data for the map
        hospitals_data = []
        for hospital in hospitals:
            hospitals_data.append({
                'id': hospital['id'],
                'name': hospital['name'],
                'lat': float(hospital['latitude']) if hospital['latitude'] else 14.2667,
                'lng': float(hospital['longitude']) if hospital['longitude'] else 121.2833,
                'location': hospital['location'] or '',
                'contact': hospital['contact_number'] or ''
            })

        # Format RHU data for the map
        rhus_data = []
        for rhu in rhus:
            rhus_data.append({
                'id': rhu['id'],
                'name': rhu['name'],
                'lat': float(rhu['latitude']) if rhu.get('latitude') is not None else None,
                'lng': float(rhu['longitude']) if rhu.get('longitude') is not None else None,
                'location': rhu['name'] or ''
            })
        
        hospitals_json = json.dumps(hospitals_data)
        rhus_json = json.dumps(rhus_data)
        
        print(f"DEBUG: Final current_assignment being passed to template: {current_assignment}")
        print(f"DEBUG: current_assignment_json: {json.dumps(current_assignment) if current_assignment else '{}'}")
        
        return render_template("driver_dashboard.html", 
                             current_assignment=current_assignment,
                             active_assignments_count=stats['active_assignments'] if stats else 0,
                             total_completed=stats['total_completed'] if stats else 0,
                             driver_phone=driver_phone,
                             driver_position=driver_position,
                             driver_current_status=driver_current_status,
                             hospitals_json=hospitals_json,
                             rhus_json=rhus_json,
                             current_assignment_json=json.dumps(current_assignment) if current_assignment else '{}')
    except Exception as e:
        print(f"DEBUG: Error loading driver dashboard: {e}")
        import traceback
        traceback.print_exc()
        import json
        print(f"DEBUG: Exception occurred in driver_dashboard: {e}")
        import traceback
        traceback.print_exc()
        return render_template("driver_dashboard.html", 
                             current_assignment=None,
                             active_assignments_count=0,
                             total_completed=0,
                             driver_phone=None,
                             driver_position=None,
                             driver_current_status='available',
                             hospitals_json=json.dumps([]),
                             rhus_json=json.dumps([]),
                             current_assignment_json='{}')
    finally:
        cur.close()


@app.route('/driver/update-profile-picture', methods=['POST'])
@login_required
def driver_update_profile_picture():
    """Update driver's profile picture"""
    if current_user.role != "driver":
        return jsonify({"error": "Unauthorized"}), 403
    
    try:
        if 'profile_picture' not in request.files:
            return jsonify({"error": "No file part"}), 400
        
        file = request.files['profile_picture']
        if file.filename == '':
            return jsonify({"error": "No selected file"}), 400
        
        if file and allowed_file(file.filename):
            # Create uploads directory if it doesn't exist
            import os
            os.makedirs('uploads', exist_ok=True)
            
            # Save file with unique name
            import uuid
            filename = f"profile_{current_user.id}_{uuid.uuid4().hex}_{file.filename}"
            filepath = os.path.join('uploads', filename)
            file.save(filepath)
            
            # Update database
            cur = mysql.connection.cursor()
            cur.execute("UPDATE users SET profile_picture=%s WHERE id=%s", 
                       (f"/uploads/{filename}", current_user.id))
            mysql.connection.commit()
            cur.close()
            
            # Update current_user object
            current_user.profile_picture = f"/uploads/{filename}"
            
            return jsonify({
                "success": True,
                "profile_picture": f"/uploads/{filename}"
            })
        else:
            return jsonify({"error": "Invalid file type"}), 400
    
    except Exception as e:
        print(f"Error updating profile picture: {e}")
        return jsonify({"error": "Failed to update profile picture"}), 500


@app.route('/driver/remove-profile-picture', methods=['POST'])
@login_required
def driver_remove_profile_picture():
    """Remove driver's profile picture"""
    if current_user.role != "driver":
        return jsonify({"error": "Unauthorized"}), 403
    
    try:
        # Update database to remove profile picture
        cur = mysql.connection.cursor()
        cur.execute("UPDATE users SET profile_picture=NULL WHERE id=%s", (current_user.id,))
        mysql.connection.commit()
        cur.close()
        
        # Update current_user object
        current_user.profile_picture = None
        
        return jsonify({
            "success": True,
            "message": "Profile picture removed"
        })
    
    except Exception as e:
        print(f"Error removing profile picture: {e}")
        return jsonify({"error": "Failed to remove profile picture"}), 500


@app.route('/driver/update-settings', methods=['POST'])
@login_required
def driver_update_settings():
    """Update driver's personal settings"""
    if current_user.role != "driver":
        return jsonify({"error": "Unauthorized"}), 403
    
    try:
        data = request.get_json()
        
        first_name = data.get('first_name', '').strip()
        last_name = data.get('last_name', '').strip()
        email = data.get('email', '').strip()
        
        if not all([first_name, last_name, email]):
            return jsonify({"error": "All fields are required"}), 400
        
        # Update database
        cur = mysql.connection.cursor()
        cur.execute("""
            UPDATE users 
            SET first_name=%s, last_name=%s, email=%s 
            WHERE id=%s
        """, (first_name, last_name, email, current_user.id))
        mysql.connection.commit()
        cur.close()
        
        # Update current_user object
        current_user.first_name = first_name
        current_user.last_name = last_name
        current_user.email = email
        
        return jsonify({
            "success": True,
            "message": "Settings updated successfully",
            "full_name": f"{first_name} {last_name}"
        })
    
    except Exception as e:
        print(f"Error updating driver settings: {e}")
        return jsonify({"error": "Failed to update settings"}), 500


@app.route('/driver/update-password', methods=['POST'])
@login_required
def driver_update_password():
    """Update driver's account password"""
    if current_user.role != "driver":
        return jsonify({'success': False, 'message': 'Unauthorized access.'}), 403

    data = request.get_json(silent=True) or {}
    current_password = (data.get('currentPassword') or '').strip()
    new_password = (data.get('newPassword') or '').strip()

    if not current_password or not new_password:
        return jsonify({'success': False, 'message': 'Please fill in all password fields.'}), 400

    if len(new_password) < 8:
        return jsonify({'success': False, 'message': 'New password must be at least 8 characters.'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute('SELECT password FROM users WHERE id=%s', (current_user.id,))
        user = cur.fetchone() or {}
        if not user or not bcrypt.check_password_hash(user['password'], current_password):
            return jsonify({'success': False, 'message': 'Current password is incorrect.'}), 400

        hashed_pw = bcrypt.generate_password_hash(new_password).decode('utf-8')
        cur.close()
        cur = mysql.connection.cursor()
        cur.execute('UPDATE users SET password=%s WHERE id=%s', (hashed_pw, current_user.id))
        mysql.connection.commit()
        return jsonify({'success': True, 'message': 'Password updated successfully.'})
    except Exception:
        mysql.connection.rollback()
        app.logger.exception('Error updating driver password')
        return jsonify({'success': False, 'message': 'Database error occurred.'}), 500
    finally:
        try:
            cur.close()
        except Exception:
            pass


@app.route('/api/rhus/map', methods=['GET'])
@login_required
def api_rhus_map():
    if current_user.role != 'driver':
        return jsonify({'success': False, 'message': 'Unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT id, name, latitude, longitude
            FROM rhu_list
            ORDER BY name ASC
        """)
        rows = cur.fetchall() or []

        rhus = []
        for row in rows:
            lat_raw = row.get('latitude')
            lng_raw = row.get('longitude')
            if lat_raw is None or lng_raw is None:
                continue

            try:
                lat = float(lat_raw)
                lng = float(lng_raw)
            except Exception:
                continue

            if lat < -90 or lat > 90 or lng < -180 or lng > 180:
                continue

            rhus.append({
                'id': row.get('id'),
                'name': row.get('name'),
                'lat': lat,
                'lng': lng,
                'location': row.get('name') or ''
            })

        return jsonify({'success': True, 'rhus': rhus})
    except Exception:
        app.logger.exception('Failed to load RHU map data')
        return jsonify({'success': False, 'message': 'Unable to load RHU map data right now.'}), 500
    finally:
        cur.close()

# ---------------------- PHO Dashboard ----------------------
@app.route('/pho/dashboard')
@login_required
def pho_dashboard():
    if current_user.role != "pho":
        flash("Unauthorized!", "danger")
        return redirect(url_for('login'))
    return render_template("pho_dashboard.html")


# --- HOSPITAL: ASSIGN HOSPITAL ACTION ---
@app.route('/assign_hospital/<int:id>', methods=['GET', 'POST'])
@login_required
def assign_hospital(id):
    if current_user.role != 'hospital':
        flash('Unauthorized', 'danger')
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if request.method == 'POST':
        hospital_id = request.form.get('hospital_id')
        if not hospital_id:
            if is_ajax:
                return jsonify({'success': False, 'message': 'Please select a hospital.'}), 400
            flash('Please select a hospital.', 'danger')
            return redirect(url_for('assign_hospital', id=id))
        try:
            # Update referral status and assign hospital
            cur.execute("""
                UPDATE referrals
                SET status=%s, hospital_id=%s
                WHERE id=%s
            """, ('assigned', hospital_id, id))
            # Add to hospital_incoming_referrals with assigned_at and assigned_by (if column exists)
            try:
                cur.execute("""
                    INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at, assigned_by)
                    VALUES (%s, %s, NOW(), %s)
                """, (id, hospital_id, current_user.id))
            except Exception as inner_e:
                msg = str(inner_e)
                if (hasattr(inner_e, 'args') and len(inner_e.args) > 0 and inner_e.args[0] == 1054) or ('1054' in msg or 'assigned_by' in msg):
                    try:
                        cur.execute("ALTER TABLE hospital_incoming_referrals ADD COLUMN assigned_by INT NULL")
                        cur.execute("""
                            INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at, assigned_by)
                            VALUES (%s, %s, NOW(), %s)
                        """, (id, hospital_id, current_user.id))
                    except Exception:
                        cur.execute("""
                            INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at)
                            VALUES (%s, %s, NOW())
                        """, (id, hospital_id))
                else:
                    raise

            # Notify the receiving hospital
            try:
                patient_name = None
                cur.execute("SELECT patient_name FROM referrals WHERE id=%s", (id,))
                row = cur.fetchone()
                if isinstance(row, dict):
                    patient_name = row.get('patient_name')
                elif row:
                    patient_name = row[0]

                from_hospital_name = None
                try:
                    cur.execute("SELECT name FROM hospital_list WHERE id=%s", (getattr(current_user, 'hospital_id', None),))
                    hrow = cur.fetchone()
                    if isinstance(hrow, dict):
                        from_hospital_name = hrow.get('name')
                    elif hrow:
                        from_hospital_name = hrow[0]
                except Exception:
                    from_hospital_name = None

                title = "New referral assigned"
                if patient_name and from_hospital_name:
                    message = f"Referral for {patient_name} was assigned to your hospital by {from_hospital_name}."
                elif patient_name:
                    message = f"Referral for {patient_name} was assigned to your hospital."
                else:
                    message = "A referral was assigned to your hospital."

                _notify_hospital_users(cur, int(hospital_id), int(id), title, message, notif_type='assigned')
            except Exception as _notify_err:
                # Never block assignment on notification failures
                print(f"DEBUG: assign_hospital notification error: {_notify_err}")
            mysql.connection.commit()
            if is_ajax:
                return jsonify({
                    'success': True,
                    'message': 'Hospital assigned successfully! Referral sent to hospital.',
                    'redirect_url': url_for('hospital_my_referrals', hospital_id=current_user.hospital_id)
                })
            flash('Hospital assigned successfully! Referral sent to hospital.', 'success')
            return redirect(url_for('hospital_incoming', hospital_id=current_user.hospital_id))
        except Exception as e:
            mysql.connection.rollback()
            if is_ajax:
                return jsonify({'success': False, 'message': f'Error assigning hospital: {str(e)}'}), 500
            flash(f'Error assigning hospital: {str(e)}', 'danger')
            return redirect(url_for('assign_hospital', id=id))
        finally:
            cur.close()
    # GET: show hospital list with capacity info (exclude current hospital)
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT h.id, h.name,
                   COALESCE(c.total_beds, 0) AS total_beds,
                   COALESCE(c.occupied_beds, 0) AS occupied_beds,
                   COALESCE(c.available_beds, 0) AS available_beds,
                   CASE
                     WHEN COALESCE(c.total_beds, 0) > 0 THEN ROUND((COALESCE(c.occupied_beds, 0) / COALESCE(c.total_beds, 1)) * 100, 0)
                     ELSE 0
                   END AS occupancy_rate,
                   COALESCE(c.emergency_beds, 0) AS emergency_beds,
                   COALESCE(c.emergency_occupied, 0) AS emergency_occupied,
                   COALESCE(c.icu_beds, 0) AS icu_beds,
                   COALESCE(c.icu_occupied, 0) AS icu_occupied,
                   COALESCE(c.ward_beds, 0) AS ward_beds,
                   COALESCE(c.ward_occupied, 0) AS ward_occupied
            FROM hospital_list h
            LEFT JOIN (
                SELECT hospital_id, total_beds, occupied_beds, available_beds,
                       emergency_beds, emergency_occupied,
                       icu_beds, icu_occupied,
                       ward_beds, ward_occupied
                FROM hospital_capacity
                WHERE (hospital_id, last_updated) IN (
                    SELECT hospital_id, MAX(last_updated)
                    FROM hospital_capacity
                    GROUP BY hospital_id
                )
            ) c ON h.id = c.hospital_id
            WHERE h.id != %s
        """, (current_user.hospital_id,))
        hospitals = cur.fetchall()
        if not hospitals:
            cur.execute("SELECT id, name FROM hospital_list")
            basic = cur.fetchall()
            enriched = []
            for h in basic:
                cap = get_hospital_capacity(h['id'])
                enriched.append({
                    'id': h['id'],
                    'name': h['name'],
                    'total_beds': cap.get('total', 0),
                    'occupied_beds': cap.get('occupied', 0),
                    'available_beds': cap.get('available', 0),
                    'occupancy_rate': cap.get('percent', 0),
                    'emergency_beds': 0,
                    'emergency_occupied': 0,
                    'icu_beds': 0,
                    'icu_occupied': 0,
                    'ward_beds': 0,
                    'ward_occupied': 0
                })
            hospitals = enriched
    except Exception as e:
        cur.execute("SELECT id, name FROM hospital_list")
        basic = cur.fetchall()
        hospitals = []
        for h in basic:
            cap = get_hospital_capacity(h['id'])
            hospitals.append({
                'id': h['id'],
                'name': h['name'],
                'total_beds': cap.get('total', 0),
                'occupied_beds': cap.get('occupied', 0),
                'available_beds': cap.get('available', 0),
                'occupancy_rate': cap.get('percent', 0),
                'emergency_beds': 0,
                'emergency_occupied': 0,
                'icu_beds': 0,
                'icu_occupied': 0,
                'ward_beds': 0,
                'ward_occupied': 0
            })
    finally:
        cur.close()

    # Fetch referral details and current hospital info
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("""
        SELECT r.*, CONCAT(u.first_name, ' ', u.last_name) AS referred_by
        FROM referrals r
        LEFT JOIN users u ON r.created_by = u.id
        WHERE r.id = %s
    """, (id,))
    referral = cur.fetchone()
    
    cur.execute("SELECT * FROM hospital_list WHERE id = %s", (current_user.hospital_id,))
    hospital = cur.fetchone()
    cur.close()

    return render_template('hospital_assign_hospital.html', referral_id=id, referral=referral, hospitals=hospitals, hospital=hospital, hospital_id=current_user.hospital_id)

# --- HOSPITAL: SEND TO LGU ACTION ---
@app.route('/send_to_lgu/<int:id>')
@login_required
def send_to_lgu(id):
    if current_user.role != 'hospital':
        flash('Unauthorized', 'danger')
        return redirect(url_for('login'))
    cur = mysql.connection.cursor()
    cur.execute("UPDATE referrals SET status=%s WHERE id=%s", ('sent to lgu', id))
    mysql.connection.commit()
    cur.close()
    flash('Referral sent to LGU.', 'info')
    return redirect(url_for('hospital_my_referrals'))


# ---------------------- RHU Dashboard (was LGU) ----------------------
@app.route("/rhu/dashboard")
@login_required
def rhu_dashboard():
    if current_user.role != "rhu":
        flash("Unauthorized!", "danger")
        return redirect(url_for("login"))

    rhu_id = current_user.rhu_id  # Use current user's RHU ID, not URL parameter
    print(f"DEBUG: rhu_dashboard called, rhu_id={rhu_id}")
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # fetch RHU info (table remains lgu_list)
    cur.execute("SELECT name FROM rhu_list WHERE id=%s", (rhu_id,))  # was lgu_list
    rhu = cur.fetchone()
    print(f"DEBUG: rhu query result={rhu}")

    cur.execute("""
        SELECT 
            COALESCE(COUNT(*), 0) AS my_referrals_total,
            COALESCE(SUM(CASE WHEN discharged_at IS NOT NULL THEN 1 END), 0) AS discharged_count,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'active' THEN 1 END), 0) AS active_count,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'pending' THEN 1 END), 0) AS pending_count,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'ongoing' THEN 1 END), 0) AS ongoing_count,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'assigned' THEN 1 END), 0) AS assigned_count,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'successful' THEN 1 END), 0) AS successful_count,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) IN ('failed','cancelled') THEN 1 END), 0) AS failed_count,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'returned' THEN 1 END), 0) AS returned_count
        FROM referrals
        WHERE rhu_id = %s;
    """, (rhu_id,))
    counts = cur.fetchone()
    print(f"DEBUG: counts={counts}")

    # Get monthly analytics (last 6 months)
    cur.execute("""
        SELECT 
            DATE_FORMAT(created_at, '%%Y-%%m') as month,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'active' THEN 1 END), 0) AS active,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'assigned' THEN 1 END), 0) AS assigned,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'successful' THEN 1 END), 0) AS successful,
            COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) IN ('failed','cancelled') THEN 1 END), 0) AS failed,
            COUNT(*) as total
        FROM referrals
        WHERE rhu_id = %s AND created_at >= DATE_SUB(NOW(), INTERVAL 6 MONTH)
        GROUP BY DATE_FORMAT(created_at, '%%Y-%%m')
        ORDER BY month ASC
    """, (rhu_id,))
    monthly_data = cur.fetchall()

    # Get recent activities (last 10)
    cur.execute("""
        SELECT 
            r.id, r.patient_name, r.status, r.created_at, r.discharged_at,
            h.name as hospital_name
        FROM referrals r
        LEFT JOIN hospital_list h ON r.hospital_id = h.id
        WHERE r.rhu_id = %s
        ORDER BY 
            CASE 
                WHEN r.discharged_at IS NOT NULL THEN r.discharged_at
                ELSE r.created_at
            END DESC
        LIMIT 10
    """, (rhu_id,))
    recent_activities = cur.fetchall()

    cur.close()

    rhu_name = rhu["name"] if rhu else "RHU"
    print(f"DEBUG: returning rhu_name={rhu_name}")
    
    return render_template(
        "rhu_dashboard.html",
        rhu=rhu_name,
        counts=counts,
        monthly_data=monthly_data,
        recent_activities=recent_activities
    )


@app.route('/rhu/report')
@login_required
def rhu_report():
    if current_user.role != 'rhu':
        flash('Unauthorized', 'danger')
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT name FROM rhu_list WHERE id=%s", (current_user.rhu_id,))
        rhu_row = cur.fetchone() or {}
        rhu_name = rhu_row.get('name') or 'RHU'

        cur.execute("""
            SELECT
                COALESCE(COUNT(*), 0) AS total_referrals,
                COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'active' THEN 1 ELSE 0 END), 0) AS active_count,
                COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'pending' THEN 1 ELSE 0 END), 0) AS pending_count,
                COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'assigned' THEN 1 ELSE 0 END), 0) AS assigned_count,
                COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) IN ('successful', 'discharged') THEN 1 ELSE 0 END), 0) AS successful_count,
                COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) IN ('failed', 'cancelled') THEN 1 ELSE 0 END), 0) AS failed_count,
                COALESCE(SUM(CASE WHEN TRIM(LOWER(status)) = 'returned' THEN 1 ELSE 0 END), 0) AS returned_count,
                COALESCE(SUM(CASE WHEN discharged_at IS NOT NULL THEN 1 ELSE 0 END), 0) AS discharged_count
            FROM referrals
            WHERE rhu_id = %s
        """, (current_user.rhu_id,))
        summary = cur.fetchone() or {}
        for key in ('total_referrals', 'active_count', 'pending_count', 'assigned_count', 'successful_count', 'failed_count', 'returned_count', 'discharged_count'):
            summary[key] = int(summary.get(key, 0) or 0)
        summary['generated_at'] = datetime.now()

        cur.execute("""
            SELECT r.*, CONCAT(u.first_name, ' ', u.last_name) AS user_name,
                   h.name AS hospital_name
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
            ORDER BY r.created_at DESC
            LIMIT 1000
        """, (current_user.rhu_id,))
        referrals = cur.fetchall() or []
        for row in referrals:
            if row.get('status'):
                row['status'] = row['status'].lower()

        cur.execute("""
            SELECT r.id AS referral_id, r.patient_name, r.primary_diagnosis,
                 h.name AS hospital_name,
                   r.discharged_at, r.created_at, r.status
            FROM referrals r
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            WHERE r.rhu_id = %s AND r.discharged_at IS NOT NULL
            ORDER BY r.discharged_at DESC
            LIMIT 30
        """, (current_user.rhu_id,))
        recent_discharged = cur.fetchall() or []

        cur.execute("""
            SELECT r.id AS referral_id, r.patient_name, r.primary_diagnosis,
                 h.name AS hospital_name,
                   r.discharged_at, r.created_at, r.status
            FROM referrals r
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            WHERE r.rhu_id = %s AND (r.discharged_at IS NOT NULL OR LOWER(TRIM(r.status)) = 'assigned')
            ORDER BY COALESCE(r.discharged_at, r.created_at) DESC
            LIMIT 1000
        """, (current_user.rhu_id,))
        all_discharged = cur.fetchall() or []
    finally:
        cur.close()

    return render_template(
        'rhu_report.html',
        rhu=rhu_name,
        summary=summary,
        referrals=referrals,
        recent_discharged=recent_discharged,
        all_discharged=all_discharged
    )

# ---------------------- RHU: My Referrals (was LGU) ----------------------
@app.route('/rhu/my_referrals')
@login_required
def rhu_my_referrals():
    if current_user.role != 'rhu':
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    status = request.args.get('status')
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    sql = """
    SELECT r.*, CONCAT(u.first_name, ' ', u.last_name) AS user_name,
           h.name AS hospital_name
    FROM referrals r
    LEFT JOIN users u ON r.created_by = u.id
    LEFT JOIN hospital_list h ON u.hospital_id = h.id
    WHERE r.rhu_id = %s AND u.role = 'rhu'
    """
    params = [current_user.rhu_id]
    if status and status != 'all':
        sql += " AND LOWER(r.status) = %s"
        params.append(status.lower())
    sql += " ORDER BY r.created_at DESC"
    cur.execute(sql, tuple(params))
    referrals = cur.fetchall()
    for rr in referrals:
        if rr.get('status'):
            rr['status'] = rr['status'].lower()
    
    # Get RHU name for sidebar
    cur.execute("SELECT name FROM rhu_list WHERE id=%s", (current_user.rhu_id,))
    rhu_row = cur.fetchone()
    rhu_name = rhu_row['name'] if rhu_row else 'RHU'
    cur.close()
    return render_template('rhu_my_referrals.html', referrals=referrals, status=status, rhu=rhu_name)


@app.route('/rhu/my_referrals_rows')
@login_required
def rhu_my_referrals_rows():
    """Lightweight HTML fragment used for polling RHU My Referrals without reloading the full page."""
    if current_user.role != 'rhu':
        return jsonify({'error': 'unauthorized'}), 403

    status = request.args.get('status')
    status_filter = (status or '').strip().lower()

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        sql = """
            SELECT r.*, CONCAT(u.first_name, ' ', u.last_name) AS user_name,
                   h.name AS hospital_name
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN hospital_list h ON u.hospital_id = h.id
            WHERE r.rhu_id = %s AND u.role = 'rhu'
        """
        params = [current_user.rhu_id]
        if status_filter and status_filter != 'all':
            sql += " AND LOWER(r.status) = %s"
            params.append(status_filter)
        sql += " ORDER BY r.created_at DESC"

        cur.execute(sql, tuple(params))
        referrals = cur.fetchall() or []
        for rr in referrals:
            if rr.get('status'):
                rr['status'] = rr['status'].lower()

        resp = make_response(render_template(
            '_rhu_my_referrals_tbody.html',
            referrals=referrals,
        ))
        resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        resp.headers['Pragma'] = 'no-cache'
        return resp
    finally:
        cur.close()
    
# ---------------------- RHU Settings / Profile / Password (was LGU) ----------------------
@app.route("/rhu/settings")
@login_required
def rhu_settings():
    if current_user.role != "rhu":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("login"))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT name FROM rhu_list WHERE id=%s", (getattr(current_user, 'rhu_id', None),))
        rhu_row = cur.fetchone()
        rhu_name = (rhu_row or {}).get('name') or 'RHU'
    finally:
        cur.close()

    return render_template("rhu_settings.html", rhu=rhu_name)

@app.route("/rhu/update-profile", methods=["POST"])
@login_required
def update_rhu_profile():
    data = request.get_json()
    first_name = data.get("firstName")
    last_name = data.get("lastName")
    email = data.get("email")

    if not first_name or not last_name or not email:
        return jsonify({"success": False, "message": "All fields are required."})

    try:
        cur = mysql.connection.cursor()
        cur.execute("""
            UPDATE users SET first_name=%s, last_name=%s, email=%s WHERE id=%s
        """, (first_name, last_name, email, current_user.id))
        mysql.connection.commit()
        cur.close()
        return jsonify({"success": True})
    except Exception as e:
        print("Error updating profile:", str(e))
        return jsonify({"success": False, "message": "Database error occurred."})

@app.route("/rhu/update-profile-picture", methods=["POST"])
@login_required
def update_rhu_profile_picture():
    if current_user.role != "rhu":
        return jsonify({"success": False, "message": "Unauthorized access."}), 403

    remove_profile_picture = False
    uploaded_file = None

    if request.is_json:
        data = request.get_json(silent=True) or {}
        remove_profile_picture = bool(data.get("removeProfilePicture"))
    else:
        uploaded_file = request.files.get("profile_picture")
        remove_profile_picture = request.form.get("removeProfilePicture") == "true"

    try:
        cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cur.execute("SELECT profile_picture FROM users WHERE id=%s", (current_user.id,))
        user_row = cur.fetchone() or {}
        current_picture = user_row.get("profile_picture")
        cur.close()

        if remove_profile_picture:
            if current_picture and isinstance(current_picture, str) and current_picture.startswith("/uploads/"):
                old_path = current_picture.lstrip("/")
                if os.path.exists(old_path):
                    try:
                        os.remove(old_path)
                    except Exception:
                        pass

            cur = mysql.connection.cursor()
            cur.execute("UPDATE users SET profile_picture=%s WHERE id=%s", (None, current_user.id))
            mysql.connection.commit()
            cur.close()
            return jsonify({"success": True, "profile_picture_url": None})

        if not uploaded_file or not uploaded_file.filename:
            return jsonify({"success": False, "message": "Please select an image file."})

        if not uploaded_file.filename.lower().endswith((".jpg", ".jpeg", ".png", ".gif", ".webp")):
            return jsonify({"success": False, "message": "Unsupported image format."})

        profile_picture_folder = os.path.join(app.config["UPLOAD_FOLDER"], "profile_pictures")
        os.makedirs(profile_picture_folder, exist_ok=True)

        filename = secure_filename(uploaded_file.filename)
        unique_filename = f"user_{current_user.id}_{int(time.time())}_{secrets.token_hex(6)}_{filename}"
        file_path = os.path.join(profile_picture_folder, unique_filename)
        uploaded_file.save(file_path)

        if current_picture and isinstance(current_picture, str) and current_picture.startswith("/uploads/"):
            old_path = current_picture.lstrip("/")
            if os.path.exists(old_path):
                try:
                    os.remove(old_path)
                except Exception:
                    pass

        profile_picture_url = url_for("uploaded_file", filename=f"profile_pictures/{unique_filename}")

        cur = mysql.connection.cursor()
        cur.execute("UPDATE users SET profile_picture=%s WHERE id=%s", (profile_picture_url, current_user.id))
        mysql.connection.commit()
        cur.close()

        return jsonify({"success": True, "profile_picture_url": profile_picture_url})
    except Exception as e:
        print("Error updating profile picture:", str(e))
        return jsonify({"success": False, "message": "Database error occurred."})

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)

@app.route("/rhu/update-password", methods=["POST"])
@login_required
def update_rhu_password():
    data = request.get_json()
    current_password = data.get("currentPassword")
    new_password = data.get("newPassword")

    if not current_password or not new_password:
        return jsonify({"success": False, "message": "Please fill in all password fields."})

    # check password
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("SELECT password FROM users WHERE id=%s", (current_user.id,))
    user = cur.fetchone()
    cur.close()

    if not bcrypt.check_password_hash(user["password"], current_password):
        return jsonify({"success": False, "message": "Current password is incorrect."})

    hashed_pw = bcrypt.generate_password_hash(new_password).decode("utf-8")
    try:
        cur = mysql.connection.cursor()
        cur.execute("UPDATE users SET password=%s WHERE id=%s", (hashed_pw, current_user.id))
        mysql.connection.commit()
        cur.close()
        return jsonify({"success": True})
    except Exception as e:
        print("Error updating password:", str(e))
        return jsonify({"success": False, "message": "Database error occurred."})

@app.route("/rhu/help-center")
@login_required
def rhu_help_center():
    if current_user.role != "rhu":
        flash("Unauthorized access!", "danger")
        return redirect(url_for("login"))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT name FROM rhu_list WHERE id=%s", (getattr(current_user, 'rhu_id', None),))
        rhu_row = cur.fetchone()
        rhu_name = (rhu_row or {}).get('name') or 'RHU'
    finally:
        cur.close()

    return render_template("rhu_help_center.html", user=current_user, rhu=rhu_name)

@app.route("/referral/<int:id>/view")
@login_required
def view_referral(id):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)  # 🔑 para dictionary
    cur.execute("SELECT * FROM referrals WHERE id = %s", (id,))
    referral = cur.fetchone()
    cur.close()

    if not referral:
        flash("Referral not found!", "danger")
        return redirect(url_for("rhu_my_referrals"))

    return render_template("view_referral.html", referral=referral)



# Edit referral
@app.route("/referral/<int:id>/edit", methods=["GET", "POST"])
@login_required
def edit_referral(id):
    cur = mysql.connection.cursor()
    if request.method == "POST":
        chief_complaint = request.form.get("chief_complaint")
        primary_diagnosis = request.form.get("primary_diagnosis")
        cur.execute("""
            UPDATE referrals 
            SET chief_complaint=%s, primary_diagnosis=%s
            WHERE id=%s
        """, (chief_complaint, primary_diagnosis, id))
        mysql.connection.commit()
        flash("Referral updated successfully!", "success")
        return redirect(url_for("rhu_my_referrals"))

    cur.execute("SELECT * FROM referrals WHERE id = %s", (id,))
    referral = cur.fetchone()
    cur.close()
    return render_template("edit_referral.html", referral=referral)


# Full referral edit form - reuse the full RHU referral form for editing
@app.route('/referral/<int:id>/edit_full', methods=['GET'])
@login_required
def edit_referral_full(id):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("SELECT * FROM referrals WHERE id = %s", (id,))
    referral = cur.fetchone()
    if not referral:
        flash('Referral not found', 'danger')
        return redirect(url_for('rhu_my_referrals'))

    # Load RHU info if available
    rhu = None
    rhu_id = referral.get('rhu_id') if referral else None
    if rhu_id:
        cur.execute("SELECT * FROM rhu_list WHERE id = %s", (rhu_id,))
        rhu = cur.fetchone()
    cur.close()
    return render_template('rhu_referral_form.html', referral=referral, rhu=rhu, editing=True)


# API endpoint to accept updates for a referral (used by the full edit form)
@app.route('/api/referrals/<int:referral_id>/update', methods=['POST'])
@login_required
def api_update_referral(referral_id):
    try:
        cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        # Verify referral exists
        cur.execute("SELECT attachments FROM referrals WHERE id = %s", (referral_id,))
        row = cur.fetchone()
        if not row:
            cur.close()
            return jsonify({'error': 'Referral not found'}), 404

        existing_attachments = []
        if row and row.get('attachments'):
            try:
                existing_attachments = json.loads(row.get('attachments'))
            except Exception:
                # fallback to comma separated
                existing_attachments = row.get('attachments').split(',') if row.get('attachments') else []

        # Whitelist of updatable fields (subset of columns used during creation)
        updatable_fields = [
            'patient_name', 'surname', 'first_name', 'middle_name', 'suffix', 'suffix_other',
            'chief_complaint', 'primary_diagnosis', 'primary_diagnosis_other', 'secondary_diagnosis', 'secondary_diagnosis_other',
            'complaint_duration', 'complaint_duration_other', 'history_illness', 'past_medical_history', 'past_medical_history_other',
            'family_history', 'medications', 'allergies', 'allergy_other', 'priority_level',
            'gender', 'gender_other', 'age', 'birthdate', 'civil_status', 'civil_status_other',
            'education', 'education_other', 'occupation', 'occupation_other',
            'province', 'municipality', 'barangay', 'street_address', 'patient_contact',
            'source_info_name', 'relationship', 'present_address', 'email', 'special_categories',
            'icd_code', 'clinical_findings', 'philhealth', 'philhealth_status', 'philhealth_other',
            'other_insurance', 'insurance_status', 'other_insurance_other', 'urgent_case', 'urgent_case_other',
            'blood_pressure', 'heart_rate', 'respiratory_rate', 'temperature', 'oxygen_saturation',
            'height', 'weight', 'bmi', 'ward_specify', 'additional_notes', 'loc', 'loc_other', 'skin', 'extremities', 'extremities_other',
            'recommendation', 'recommendation_other', 'setup_required', 'setup_required_other', 'contribution_status'
        ]

        set_clauses = []
        params = []

        # Handle normal fields and checkbox/list fields
        for field in updatable_fields:
            if field in request.form:
                # Fields that should be stored as JSON values/arrays
                if field in ('contribution_status', 'insurance_status', 'urgent_case', 'recommendation', 'setup_required', 'past_medical_history', 'loc', 'skin', 'extremities'):
                    values = request.form.getlist(field)
                    if values:
                        try:
                            # Some clients may send a JSON string already
                            if len(values) == 1 and isinstance(values[0], str) and (values[0].startswith('[') or values[0].startswith('{') or values[0].startswith('"')):
                                parsed = json.loads(values[0])
                                val = json.dumps(parsed)
                            else:
                                val = json.dumps(values)
                        except Exception:
                            # Fallback: store values as JSON array (best-effort)
                            val = json.dumps(values)
                    else:
                        # If no values provided, set to NULL so DB JSON checks won't fail
                        val = None
                else:
                    val = request.form.get(field)

                # Cast age to int if present
                if val is not None and field == 'age':
                    try:
                        val = int(val) if val != '' else None
                    except Exception:
                        val = None

                if val is not None:
                    set_clauses.append(f"{field} = %s")
                    params.append(val)

        # Handle file attachments (append to existing)
        uploaded_files = request.files.getlist('attachments[]') if 'attachments[]' in request.files else []
        new_files = []
        if uploaded_files and uploaded_files[0].filename != '':
            for file in uploaded_files:
                if file and file.filename != '':
                    filename = secure_filename(file.filename)
                    filepath = os.path.join('static/uploads', filename)
                    file.save(filepath)
                    new_files.append(filename)

        # Handle removal of existing attachments (if user checked any 'remove_attachments')
        remove_list = request.form.getlist('remove_attachments') if 'remove_attachments' in request.form else []
        if remove_list:
            for fname in remove_list:
                try:
                    if fname in existing_attachments:
                        # Remove file from disk if present
                        try:
                            path = os.path.join('static', 'uploads', fname)
                            if os.path.exists(path):
                                os.remove(path)
                        except Exception:
                            pass
                        # Remove from the existing list
                        try:
                            existing_attachments.remove(fname)
                        except ValueError:
                            pass
                except Exception:
                    continue

        # If there are any changes to attachments (removed or new), update the attachments field
        if new_files or remove_list:
            final_attachments = existing_attachments + new_files
            set_clauses.append('attachments = %s')
            params.append(json.dumps(final_attachments))

        if not set_clauses:
            cur.close()
            return jsonify({'error': 'No updatable fields provided'}), 400

        params.append(referral_id)
        sql = f"UPDATE referrals SET {', '.join(set_clauses)} WHERE id = %s"
        cur.execute(sql, tuple(params))
        mysql.connection.commit()
        cur.close()
        return jsonify({'success': True})
    except Exception as e:
        app.logger.exception("Error updating referral %s", referral_id)
        try:
            cur.close()
        except Exception:
            pass
        return jsonify({'error': str(e)}), 500

@app.route("/users/<int:user_id>/edit", methods=["GET", "POST"])
@login_required
def edit_user(user_id):
    if current_user.role != "admin":
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()
    
    if request.method == "POST":
        first_name = request.form.get("first_name")
        last_name = request.form.get("last_name")
        email = request.form.get("email")
        role = request.form.get("role")

        # Prevent current admin from downgrading their own role while using admin pages.
        if user_id == current_user.id and role != "admin":
            cur.close()
            flash("Hindi puwede palitan ang sarili mong admin role habang naka-login.", "warning")
            return redirect(url_for("usermanagement"))

        # Forms use rhu_id/hospital_id; clear unrelated affiliation based on selected role.
        rhu_id = request.form.get("rhu_id")
        hospital_id = request.form.get("hospital_id")

        rhu_id = int(rhu_id) if rhu_id and rhu_id.isdigit() else None
        hospital_id = int(hospital_id) if hospital_id and hospital_id.isdigit() else None

        if role == "rhu":
            hospital_id = None
        elif role == "hospital":
            rhu_id = None
        else:
            rhu_id = None
            hospital_id = None

        # Some DBs still have legacy lgu_id while others only have rhu_id.
        db_name = app.config.get('MYSQL_DB') or None
        has_lgu = False
        try:
            if db_name:
                cur.execute("""
                    SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS
                    WHERE TABLE_SCHEMA=%s AND TABLE_NAME='users' AND COLUMN_NAME='lgu_id'
                """, (db_name,))
                has_lgu = cur.fetchone() is not None
        except Exception:
            has_lgu = False

        if has_lgu:
            cur.execute("""
                UPDATE users
                SET first_name=%s, last_name=%s, email=%s, role=%s, rhu_id=%s, lgu_id=%s, hospital_id=%s
                WHERE id=%s
            """, (first_name, last_name, email, role, rhu_id, rhu_id, hospital_id, user_id))
        else:
            cur.execute("""
                UPDATE users
                SET first_name=%s, last_name=%s, email=%s, role=%s, rhu_id=%s, hospital_id=%s
                WHERE id=%s
            """, (first_name, last_name, email, role, rhu_id, hospital_id, user_id))

        mysql.connection.commit()
        flash("User updated successfully!", "success")
        return redirect(url_for("usermanagement"))

    # Fetch user details for the edit form
    cur.execute("SELECT * FROM users WHERE id = %s", (user_id,))
    user = cur.fetchone()
    cur.close()

    return render_template("edit_user.html", user=user)

# Print referral
@app.route("/referral/<int:id>/print")
@login_required
def print_referral(id):
    cur = mysql.connection.cursor()
    cur.execute("SELECT * FROM referrals WHERE id = %s", (id,))
    referral = cur.fetchone()
    cur.close()
    return render_template("print_referral.html", referral=referral)

@app.route('/send_to_pho/<int:id>')
@login_required
def send_to_pho(id):
    if current_user.role != "rhu":
        flash("Unauthorized!", "danger")
        return redirect(url_for("login"))

    cur = mysql.connection.cursor()
    cur.execute("UPDATE referrals SET status = %s WHERE id = %s", ("Pending", id))
    mysql.connection.commit()
    cur.close()

    flash("Referral sent to PHO and is now pending!", "info")
    return redirect(url_for('rhu_my_referrals'))

@app.route('/referral/<int:referral_id>/details_json')
@login_required
def referral_details_json(referral_id):
    """Fetch detailed information about a referral"""
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT r.*, 
                   CONCAT(u.first_name, ' ', u.last_name) AS referred_by
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.id = %s
        """, (referral_id,))
        referral = cur.fetchone()
        cur.close()
        
        if not referral:
            return jsonify({'error': 'Referral not found'}), 404
        
        return jsonify({'referral': referral})
    except Exception as e:
        cur.close()
        return jsonify({'error': str(e)}), 500

@app.route('/referral/create', methods=['POST'])
@login_required
def create_referral():
    if current_user.role != "rhu":
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    patient_name = request.form['patient_name']
    chief_complaint = request.form['chief_complaint']
    primary_diagnosis = request.form['primary_diagnosis']

    cur = mysql.connection.cursor()
    # referrals: insert/use rhu_id
    cur.execute("""
        INSERT INTO referrals (patient_name, chief_complaint, primary_diagnosis, status, rhu_id)
        VALUES (%s, %s, %s, 'Draft', %s)
    """, (patient_name, chief_complaint, primary_diagnosis, current_user.rhu_id))
    mysql.connection.commit()
    cur.close()

    flash("Referral created!", "success")
    return redirect(url_for('rhu_my_referrals'))


# ---------------------- Referral Form (was LGU) ----------------------
@app.route("/referral", methods=["GET", "POST"])
@login_required
def referral_form():
    if current_user.role != "rhu":
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    if request.method == "POST":
        # Combine patient name
        surname = request.form.get("surname", "").strip()
        first_name = request.form.get("first_name", "").strip()
        middle_name = request.form.get("middle_name", "").strip()
        patient_name = f"{surname}, {first_name} {middle_name}".strip()

        # Validation
        if not surname or not first_name:
            flash("Patient name is required!", "danger")
            return redirect(url_for("referral_form"))

        chief_complaint = request.form.get("chief_complaint", "").strip()
        if not chief_complaint:
            flash("Chief complaint is required!", "danger")
            return redirect(url_for("referral_form"))

        # Collect all form data (keep as is)
        # Special categories: read from checkbox group 'special_categories' and handle 'Other'
        special_categories_list = request.form.getlist("special_categories")
        if "Other" in special_categories_list:
            category_other_text = request.form.get("category_other_text", "").strip()
            if category_other_text:
                special_categories_list = [c for c in special_categories_list if c != "Other"]
                special_categories_list.append(category_other_text)
        special_categories_json = json.dumps(special_categories_list if special_categories_list else [])
        data = {
            "email": current_user.email,
            "priority_level": request.form.get("priority_level", "good"),
            "navigator_name": request.form.get("navigator_name"),
            "patient_name": patient_name,
            "surname": surname,
            "first_name": first_name,
            "middle_name": middle_name,
            "birthdate": request.form.get("birthdate"),
            "age": request.form.get("age"),
            "gender": request.form.get("gender"),
            "civil_status": request.form.get("civil_status"),
            "education": request.form.get("education"),
            "occupation": request.form.get("occupation"),
            "province": request.form.get("province"),
            "municipality": request.form.get("municipality"),
            "barangay": request.form.get("barangay"),
            "street_address": request.form.get("street_address"),
            "present_address": request.form.get("present_address"),
            "patient_contact": request.form.get("patient_contact"),
            "special_categories": special_categories_json,
            "source_info_name": request.form.get("source_info_name"),
            "relationship": request.form.get("relationship"),
            "chief_complaint": chief_complaint,
            "complaint_duration": request.form.get("complaint_duration"),
            "history_illness": request.form.get("history_illness"),
            "past_medical_history": request.form.get("past_medical_history"),
            "family_history": request.form.get("family_history"),
            "medications": request.form.get("medications"),
            "allergies": request.form.get("allergies"),
            "primary_diagnosis": request.form.get("primary_diagnosis"),
            "secondary_diagnosis": request.form.get("secondary_diagnosis"),
            "icd_code": request.form.get("icd_code"),
            "clinical_findings": request.form.get("clinical_findings"),
            "philhealth": request.form.get("philhealth"),
            "contribution_status": json.dumps(request.form.getlist("contribution_status")),
            "other_insurance": request.form.get("other_insurance"),
            "insurance_status": json.dumps(request.form.getlist("insurance_status")),
            "blood_pressure": request.form.get("blood_pressure"),
            "heart_rate": request.form.get("heart_rate"),
            "respiratory_rate": request.form.get("respiratory_rate"),
            "temperature": request.form.get("temperature"),
            "oxygen_saturation": request.form.get("oxygen_saturation"),
            "height": request.form.get("height"),
            "weight": request.form.get("weight"),
            "bmi": request.form.get("bmi"),
            "urgent_case": json.dumps(request.form.getlist("urgent_case")),
            "loc": json.dumps(request.form.getlist("loc")),
            "skin": json.dumps(request.form.getlist("skin")),
            "extremities": json.dumps(request.form.getlist("extremities")),
            "recommendation": json.dumps(request.form.getlist("recommendation")),
            "setup_required": json.dumps(request.form.getlist("setup_required")),
            "ward_specify": request.form.get("ward_specify"),
            "additional_notes": request.form.get("additional_notes")
        }

        # Compute age from birthdate if age not provided
        birthdate_val = request.form.get("birthdate", "").strip()
        age_val = (request.form.get("age") or "").strip()
        if not age_val and birthdate_val:
            try:
                from datetime import datetime, date
                b = datetime.strptime(birthdate_val, "%Y-%m-%d").date()
                today = date.today()
                calculated_age = today.year - b.year - ((today.month, today.day) < (b.month, b.day))
                age_val = str(calculated_age)
            except Exception:
                age_val = request.form.get("age", "")
        # Normalize age to integer when possible
        try:
            data["age"] = int(float(age_val)) if age_val else None
        except Exception:
            data["age"] = age_val if age_val else None

        # Fix: always use rhu_id for RHU referrals
        data["created_by"] = current_user.id
        data["rhu_id"] = current_user.rhu_id

        # Handle file uploads
        uploaded_files = request.files.getlist("attachments[]")
        file_paths = []
        for file in uploaded_files:
            if file and file.filename != "":
                filename = secure_filename(file.filename)
                filepath = os.path.join(app.config["UPLOAD_FOLDER"], filename)
                file.save(filepath)
                file_paths.append(filename)
        data["attachments"] = json.dumps(file_paths)
        # Log attachments for debugging
        if file_paths:
            app.logger.info(f"[Attachments] RHU referral uploaded files by user {getattr(current_user, 'id', 'unknown')}: {file_paths}")
        else:
            app.logger.info(f"[Attachments] RHU referral received no files from user {getattr(current_user, 'id', 'unknown')}")

        # Capture suffix field
        suffix = request.form.get("suffix_name", "").strip()
        suffix_other = ""
        if suffix == "Other":
            suffix_other = request.form.get("suffix_other_text", "").strip()
        
        data["suffix"] = suffix
        data["suffix_other"] = suffix_other

        # Capture civil_status field
        civil_status = request.form.get("civil_status", "").strip()
        civil_status_other = ""
        if civil_status == "Other":
            civil_status_other = request.form.get("civil_status_other_text", "").strip()
        
        data["civil_status"] = civil_status
        data["civil_status_other"] = civil_status_other

        # Capture education field
        education = request.form.get("education", "").strip()
        education_other = ""
        if education == "Other":
            education_other = request.form.get("education_other_text", "").strip()
        
        data["education"] = education
        data["education_other"] = education_other

        # Capture occupation field
        occupation = request.form.get("occupation", "").strip()
        occupation_other = ""
        if occupation == "Other":
            occupation_other = request.form.get("occupation_other_text", "").strip()
        
        data["occupation"] = occupation
        data["occupation_other"] = occupation_other

        # Capture complaint_duration field
        complaint_duration = request.form.get("complaint_duration", "").strip()
        complaint_duration_other = ""
        if complaint_duration == "Other":
            complaint_duration_other = request.form.get("complaint_duration_other", "").strip()
        
        data["complaint_duration"] = complaint_duration
        data["complaint_duration_other"] = complaint_duration_other

        # Capture primary_diagnosis field
        primary_diagnosis = request.form.get("primary_diagnosis", "").strip()
        primary_diagnosis_other = ""
        if primary_diagnosis == "Other":
            primary_diagnosis_other = request.form.get("primary_diagnosis_other", "").strip()
        
        data["primary_diagnosis"] = primary_diagnosis
        data["primary_diagnosis_other"] = primary_diagnosis_other

        # Capture secondary_diagnosis field
        secondary_diagnosis = request.form.get("secondary_diagnosis", "").strip()
        secondary_diagnosis_other = ""
        if secondary_diagnosis == "Other":
            secondary_diagnosis_other = request.form.get("secondary_diagnosis_other", "").strip()
        
        data["secondary_diagnosis"] = secondary_diagnosis
        data["secondary_diagnosis_other"] = secondary_diagnosis_other

        # Capture allergies field (handles both "Other" and "Food" cases)
        allergies = request.form.get("allergies", "").strip()
        allergy_other = ""
        if allergies == "Other":
            allergy_other = request.form.get("allergy_other_text", "").strip()
        elif allergies == "Food":
            allergy_other = request.form.get("allergy_food_text", "").strip()
        
        data["allergies"] = allergies
        data["allergy_other"] = allergy_other

        # Capture urgent_case field
        urgent_case_list = request.form.getlist("urgent_case")
        urgent_case_other = ""
        if "Other" in urgent_case_list:
            # Support multiple possible field names from forms
            urgent_case_other = request.form.get("urgent_case_other_text", "").strip() or request.form.get("urgent_other_text", "").strip()
        
        data["urgent_case"] = json.dumps(urgent_case_list)
        data["urgent_case_other"] = urgent_case_other

        # Capture loc (Level of Consciousness) field
        loc_list = request.form.getlist("loc")
        loc_other = ""
        if "Other" in loc_list:
            loc_other = request.form.get("loc_other_text", "").strip()
        
        data["loc"] = json.dumps(loc_list)
        data["loc_other"] = loc_other

        # Capture recommendation field
        recommendation_list = request.form.getlist("recommendation")
        recommendation_other = ""
        if "Other" in recommendation_list:
            recommendation_other = request.form.get("recommendation_other_text", "").strip()
        
        data["recommendation"] = json.dumps(recommendation_list)
        data["recommendation_other"] = recommendation_other

        # Capture setup_required field
        setup_required_list = request.form.getlist("setup_required")
        setup_required_other = ""
        if "Other" in setup_required_list:
            setup_required_other = request.form.get("setup_other_text", "").strip()
        
        data["setup_required"] = json.dumps(setup_required_list)
        data["setup_required_other"] = setup_required_other

        # Capture extremities field
        extremities_list = request.form.getlist("extremities")
        extremities_other = ""
        # Prefer explicit Others textbox even if the checkbox wasn't ticked
        explicit_other_text = request.form.get("skin_extremities_others_text", "").strip() or request.form.get("extremities_other_text", "").strip()
        if explicit_other_text:
            extremities_other = explicit_other_text
            if ("Other" not in extremities_list and "Others" not in extremities_list):
                extremities_list.append("Others")
        else:
            if "Other" in extremities_list or "Others" in extremities_list:
                # Support multiple possible field names coming from different forms
                extremities_other = request.form.get("extremities_other_text", "").strip() or request.form.get("skin_extremities_others_text", "").strip()
        # Fallback: user might have typed findings into the extremities_findings textarea
        if not extremities_other:
            extremities_other = request.form.get("extremities_findings", "").strip()
            if extremities_other and ("Other" not in extremities_list and "Others" not in extremities_list):
                extremities_list.append("Others")
        
        data["extremities"] = json.dumps(extremities_list)
        data["extremities_other"] = extremities_other

        # Capture philhealth field
        philhealth = request.form.get("philhealth", "").strip()
        philhealth_status = json.dumps(request.form.getlist("contribution_status"))
        philhealth_other = ""
        if "Other" in request.form.getlist("contribution_status"):
            philhealth_other = request.form.get("philhealth_other_text", "").strip()
        
        data["philhealth"] = philhealth
        data["philhealth_status"] = philhealth_status
        data["philhealth_other"] = philhealth_other

        # Capture other_insurance field
        other_insurance = request.form.get("other_insurance", "").strip()
        insurance_status = json.dumps(request.form.getlist("insurance_status"))
        other_insurance_other = ""
        if "Other" in request.form.getlist("insurance_status"):
            other_insurance_other = request.form.get("other_insurance_other_text", "").strip()
        
        data["other_insurance"] = other_insurance
        data["insurance_status"] = insurance_status
        data["other_insurance_other"] = other_insurance_other

        # Capture past_medical_history field
        # RHU form uses checkbox name 'past_medical'; hospital form may use 'past_medical_history' or text area.
        past_medical_list = request.form.getlist("past_medical") or request.form.getlist("past_medical_history")
        past_medical_history = ""
        past_medical_history_other = ""
        if past_medical_list:
            # If "Other" selected, try to get the other text from possible field names
            other_text = request.form.get("other_medical_text", "").strip() or request.form.get("past_medical_history_other_text", "").strip() or request.form.get("past_medical_history_other", "").strip()
            if "Other" in past_medical_list and other_text:
                past_medical_list = [p for p in past_medical_list if p != "Other"]
                past_medical_list.append(other_text)
                past_medical_history_other = other_text
            past_medical_history = ", ".join(past_medical_list)
        else:
            # Fallback to a textarea input if present
            past_medical_history = request.form.get("past_medical_history", "").strip()
            if past_medical_history and past_medical_history.upper() == "OTHER":
                past_medical_history_other = request.form.get("past_medical_history_other_text", "").strip()

        data["past_medical_history"] = past_medical_history
        data["past_medical_history_other"] = past_medical_history_other

        # Capture gender (handle 'Other')
        gender_val = request.form.get("gender", "").strip()
        gender_other = ""
        if gender_val == "Other":
            gender_other = request.form.get("gender_other_text", "").strip()
            gender_val = gender_other if gender_other else "Other"
        data["gender"] = gender_val
        data["gender_other"] = gender_other

        # Insert into DB (change lgu_id to rhu_id in SQL)
        sql = """INSERT INTO referrals 
         (rhu_id, created_by, priority_level, email, navigator_name, patient_name, surname, first_name, middle_name, birthdate, age, gender, civil_status, civil_status_other, education, education_other, occupation, occupation_other, province, municipality, barangay, street_address, present_address, patient_contact, special_categories, source_info_name, relationship, suffix, suffix_other,
          chief_complaint, complaint_duration, complaint_duration_other, history_illness, past_medical_history, past_medical_history_other, family_history, medications, allergies, allergy_other,
          primary_diagnosis, primary_diagnosis_other, secondary_diagnosis, secondary_diagnosis_other, icd_code, clinical_findings,
          philhealth, philhealth_status, philhealth_other, other_insurance, insurance_status, other_insurance_other,
          blood_pressure, heart_rate, respiratory_rate, temperature, oxygen_saturation, height, weight, bmi,
          urgent_case, urgent_case_other, loc, loc_other, skin, extremities, extremities_other, recommendation, recommendation_other, setup_required, setup_required_other, ward_specify,
          attachments, additional_notes)
         VALUES (%(rhu_id)s, %(created_by)s, %(priority_level)s, %(email)s, %(navigator_name)s, %(patient_name)s, %(surname)s, %(first_name)s, %(middle_name)s, %(birthdate)s, %(age)s, %(gender)s, %(civil_status)s, %(civil_status_other)s, %(education)s, %(education_other)s, %(occupation)s, %(occupation_other)s, %(province)s, %(municipality)s, %(barangay)s, %(street_address)s, %(present_address)s, %(patient_contact)s, %(special_categories)s, %(source_info_name)s, %(relationship)s, %(suffix)s, %(suffix_other)s,
          %(chief_complaint)s, %(complaint_duration)s, %(complaint_duration_other)s, %(history_illness)s, %(past_medical_history)s, %(past_medical_history_other)s, %(family_history)s, %(medications)s, %(allergies)s, %(allergy_other)s,
          %(primary_diagnosis)s, %(primary_diagnosis_other)s, %(secondary_diagnosis)s, %(secondary_diagnosis_other)s, %(icd_code)s, %(clinical_findings)s,
          %(philhealth)s, %(philhealth_status)s, %(philhealth_other)s, %(other_insurance)s, %(insurance_status)s, %(other_insurance_other)s,
          %(blood_pressure)s, %(heart_rate)s, %(respiratory_rate)s, %(temperature)s, %(oxygen_saturation)s, %(height)s, %(weight)s, %(bmi)s,
          %(urgent_case)s, %(urgent_case_other)s, %(loc)s, %(loc_other)s, %(skin)s, %(extremities)s, %(extremities_other)s, %(recommendation)s, %(recommendation_other)s, %(setup_required)s, %(setup_required_other)s, %(ward_specify)s,
          %(attachments)s, %(additional_notes)s)"""

        referral_id = None
        success = False

        try:
            cur = mysql.connection.cursor()
            cur.execute(sql, data)
            mysql.connection.commit()
            
            # Get the inserted referral ID
            referral_id = cur.lastrowid

            # DEBUG: verify inserted referral values
            try:
                cur.execute("SELECT special_categories, age, past_medical_history, past_medical_history_other FROM referrals WHERE id = %s", (referral_id,))
                _row = cur.fetchone()
                if _row:
                    print(f"DEBUG: inserted referral_id={referral_id}, special_categories={_row[0]}, age={_row[1]}, past_medical_history={_row[2]}, past_medical_history_other={_row[3]}")
                else:
                    print(f"DEBUG: inserted referral_id={referral_id}, no row fetched")
            except Exception as _debug_e:
                print(f"DEBUG: could not fetch inserted referral: {_debug_e}")

            # NOTE: Referral will be assigned to a specific hospital when RHU selects one
            # Do NOT automatically add to all hospitals - this causes cross-hospital visibility issues
            
            flash("Referral submitted successfully!", "success")
            success = True
        except Exception as e:
            mysql.connection.rollback()
            flash("Database Error: " + str(e), "danger")
        finally:
            cur.close()

        if success:
            return redirect(url_for("referral_form", submitted=1, referral_id=referral_id))
        return redirect(url_for("referral_form"))

    # Get RHU info for template
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("SELECT * FROM rhu_list WHERE id = %s", (current_user.rhu_id,))
    rhu = cur.fetchone()
    cur.close()

    return render_template("rhu_referral_form.html", rhu=rhu, rhu_id=current_user.rhu_id)

# RHU referral cancel route (keep only one definition)
@app.route("/rhu/referral/<int:id>/cancel")
@login_required
def cancel_referral(id):
    if current_user.role != "rhu":
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))
    cur = mysql.connection.cursor()
    cur.execute("UPDATE referrals SET status='Cancelled' WHERE id=%s", (id,))
    mysql.connection.commit()
    cur.close()
    flash("Referral cancelled.", "warning")
    return redirect(url_for("rhu_my_referrals"))


# Debug route to inspect DB rows for a referral
@app.route('/_debug/referral/<int:id>')
@login_required
def debug_referral(id):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cur.execute("SELECT id, lgu_id, hospital_id, created_by, status, created_at FROM referrals WHERE id=%s", (id,))
    r = cur.fetchone()
    cur.execute("SELECT * FROM lgu_incoming_referrals WHERE referral_id=%s ORDER BY assigned_at DESC LIMIT 5", (id,))
    incoming = cur.fetchall()
    cur.close()
    return jsonify({'referral': r, 'lgu_incoming': incoming})

@app.route('/_debug/referrals')
@login_required
def debug_referrals():
    """
    Debug endpoint: return referrals as JSON.
    Optional query params:
      - id: exact referral id
      - status: filter by status (case-insensitive)
      - created_by: filter by user id who created the referral
    Example: /_debug/referrals?status=pending
    """
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    sql = "SELECT * FROM referrals"
    params = []
    filters = []

    rid = request.args.get('id')
    if rid:
        filters.append("id = %s")
        params.append(rid)

    status = request.args.get('status')
    if status:
        filters.append("LOWER(status) = %s")
        params.append(status.lower())

    created_by = request.args.get('created_by')
    if created_by:
        filters.append("created_by = %s")
        params.append(created_by)

    if filters:
        sql += " WHERE " + " AND ".join(filters)

    sql += " ORDER BY created_at DESC LIMIT 500"
    cur.execute(sql, tuple(params))
    rows = cur.fetchall()
    cur.close()
    return jsonify(rows)

@app.route('/api/referrals')
@login_required
def api_referrals():
    """
    Return referrals from the referrals table only.
    Optional query params:
      - id: exact referral id
      - status: filter by status (case-insensitive)
      - created_by: filter by creator id
    Example: /api/referrals?status=assigned
    """
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    sql = "SELECT * FROM referrals"
    clauses = []
    params = []

    rid = request.args.get('id')
    if rid:
        clauses.append("id = %s")
        params.append(rid)

    status = request.args.get('status')
    if status:
        clauses.append("LOWER(status) = %s")
        params.append(status.lower())

    created_by = request.args.get('created_by')
    if created_by:
        clauses.append("created_by = %s")
        params.append(created_by)

    if clauses:
        sql += " WHERE " + " AND ".join(clauses)

    sql += " ORDER BY created_at DESC LIMIT 500"
    cur.execute(sql, tuple(params))
    rows = cur.fetchall()
    cur.close()
    return jsonify(rows)


@app.route('/api/rhus/<int:rhu_id>')
@login_required
def api_get_rhu(rhu_id):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Basic RHU info
        cur.execute("SELECT id, name, latitude, longitude FROM rhu_list WHERE id=%s", (rhu_id,))
        r = cur.fetchone()
        if not r:
            return jsonify({'error': 'RHU not found'}), 404

        # Count active users for this RHU
        cur.execute("SELECT COUNT(*) AS cnt FROM users WHERE rhu_id=%s AND is_active=1", (rhu_id,))
        uc = cur.fetchone()
        user_count = int(uc['cnt']) if uc and 'cnt' in uc else 0

        # Count active referrals assigned to this RHU
        cur.execute("SELECT COUNT(*) AS cnt FROM referrals WHERE rhu_id=%s AND LOWER(TRIM(status)) IN ('active','assigned')", (rhu_id,))
        rc = cur.fetchone()
        active_referrals = int(rc['cnt']) if rc and 'cnt' in rc else 0

        # Count discharged (example: status = discharged)
        cur.execute("SELECT COUNT(*) AS cnt FROM referrals WHERE rhu_id=%s AND LOWER(TRIM(status)) = 'discharged'", (rhu_id,))
        dc = cur.fetchone()
        discharged_count = int(dc['cnt']) if dc and 'cnt' in dc else 0

        location = None
        if r.get('latitude') is not None and r.get('longitude') is not None:
            location = f"{r.get('latitude')}, {r.get('longitude')}"

        data = {
            'id': r['id'],
            'name': r.get('name'),
            'location': location,
            'contact_number': r.get('contact_number') if 'contact_number' in r else None,
            'created_at': r.get('created_at') if 'created_at' in r else None,
            'user_count': user_count,
            'active_referrals': active_referrals,
            'discharged_count': discharged_count,
            'status': 'Active'
        }
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/api/rhus/<int:rhu_id>/referrals')
@login_required
def api_get_rhu_referrals(rhu_id):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        status = request.args.get('status')
        params = [rhu_id]
        # Return full referral rows so the frontend modal can display complete details
        sql = "SELECT * FROM referrals WHERE rhu_id=%s"
        if status and status != 'all':
            sql += " AND LOWER(TRIM(status)) = %s"
            params.append(status.lower())
        sql += " ORDER BY created_at DESC LIMIT 500"
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()
        # Normalize values (datetime -> string) and add tab metadata expected by frontend
        for row in rows:
            # stringify datetime fields to avoid JSON serialization issues
            for k, v in list(row.items()):
                try:
                    if isinstance(v, datetime):
                        row[k] = v.strftime('%Y-%m-%d %H:%M:%S')
                    elif v is None:
                        row[k] = None
                    else:
                        # leave numbers and strings as-is; convert bytes to str
                        if isinstance(v, (bytes, bytearray)):
                            row[k] = v.decode('utf-8', errors='ignore')
                except Exception:
                    row[k] = str(v)

            s = (row.get('status') or '').lower()
            if s in ('assigned','active'):
                row['tab_name'] = 'Active'
                row['tab_color'] = 'success'
            elif s in ('discharged','successful'):
                row['tab_name'] = 'Successful'
                row['tab_color'] = 'primary'
            elif s in ('failed','returned'):
                row['tab_name'] = s.title()
                row['tab_color'] = 'danger'
            else:
                row['tab_name'] = s.title() or 'All'
                row['tab_color'] = 'secondary'
        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/api/hospitals/<int:hospital_id>')
@login_required
def api_get_hospital(hospital_id):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT * FROM hospital_list WHERE id=%s", (hospital_id,))
        h = cur.fetchone()
        if not h:
            return jsonify({'error': 'not found'}), 404

        # Get latest capacity
        cur.execute("SELECT total_beds, occupied_beds, available_beds, emergency_beds AS er_beds, ward_beds, icu_beds FROM hospital_capacity WHERE hospital_id = %s ORDER BY last_updated DESC LIMIT 1", (hospital_id,))
        cap = cur.fetchone() or {}

        # Normalize fields
        data = {}
        for k, v in list(h.items()):
            try:
                if isinstance(v, datetime):
                    data[k] = v.strftime('%Y-%m-%d %H:%M:%S')
                elif v is None:
                    data[k] = None
                else:
                    if isinstance(v, (bytes, bytearray)):
                        data[k] = v.decode('utf-8', errors='ignore')
                    else:
                        data[k] = v
            except Exception:
                data[k] = str(v)

        # Add capacity fields with defaults
        data['er_beds'] = cap.get('er_beds') or cap.get('emergency_beds') or 0
        data['ward_beds'] = cap.get('ward_beds') or 0
        data['icu_beds'] = cap.get('icu_beds') or 0
        data['available_beds'] = cap.get('available_beds') or cap.get('available') or 0

        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/api/hospitals/<int:hospital_id>/referrals')
@login_required
def api_get_hospital_referrals(hospital_id):
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        status = request.args.get('status')
        params = [hospital_id, hospital_id]
        # Include referrals directly tied to hospital and those appearing in hospital_incoming_referrals
        sql = "SELECT DISTINCT r.* FROM referrals r LEFT JOIN hospital_incoming_referrals hir ON r.id = hir.referral_id WHERE (r.hospital_id = %s OR hir.hospital_id = %s)"
        if status and status != 'all':
            sql += " AND LOWER(TRIM(r.status)) = %s"
            params.append(status.lower())
        sql += " ORDER BY r.created_at DESC LIMIT 500"
        cur.execute(sql, tuple(params))
        rows = cur.fetchall()

        # Normalize values (datetime -> string) and add tab metadata expected by frontend
        for row in rows:
            for k, v in list(row.items()):
                try:
                    if isinstance(v, datetime):
                        row[k] = v.strftime('%Y-%m-%d %H:%M:%S')
                    elif v is None:
                        row[k] = None
                    else:
                        if isinstance(v, (bytes, bytearray)):
                            row[k] = v.decode('utf-8', errors='ignore')
                except Exception:
                    row[k] = str(v)

            s = (row.get('status') or '').lower()
            if s in ('assigned','active'):
                row['tab_name'] = 'Active'
                row['tab_color'] = 'success'
            elif s in ('discharged','successful'):
                row['tab_name'] = 'Successful'
                row['tab_color'] = 'primary'
            elif s in ('failed','returned'):
                row['tab_name'] = s.title()
                row['tab_color'] = 'danger'
            else:
                row['tab_name'] = s.title() or 'All'
                row['tab_color'] = 'secondary'

        return jsonify(rows)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

# Duplicate hospital API handlers removed. Only the first definitions remain above.


@app.route("/hospital/<int:hospital_id>/discharged")
@login_required
def hospital_discharged_patients(hospital_id):
    if not _can_access_hospital_context(hospital_id):
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    embed_mode = request.args.get('embed') == '1'

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # hospital info
    cur.execute("SELECT * FROM hospital_list WHERE id = %s", (hospital_id,))
    hospital = cur.fetchone()

    # Build comprehensive SELECT with ALL necessary fields for discharged patients view
    # Include patients with discharge_method set (ready for RHU assignment) OR already discharged
    all_fields_query = """
         SELECT hir.referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
               COALESCE(hir.bed_type, r.bed_type, '') AS bed_type,
               hir.admitted_at, hir.discharged_at, r.created_at, hir.accepted_at,
               rl.name AS rhu_name, COALESCE(hir.discharge_method, r.discharge_method) as discharge_method,
             NULLIF(TRIM(CONCAT(COALESCE(u.first_name,''), ' ', COALESCE(u.last_name,''))), '') AS referred_by,
               r.age, r.gender, r.present_address, r.patient_contact,
               r.priority_level, r.history_illness, r.allergies, r.allergy_other, r.medications,
               r.blood_pressure, r.heart_rate, r.temperature, r.respiratory_rate,
               r.oxygen_saturation, r.height, r.weight, r.bmi,
               r.philhealth, r.philhealth_status, r.philhealth_other,
               r.urgent_case, r.urgent_case_other,
               r.loc, r.loc_other,
               r.skin, r.extremities, r.extremities_other,
               r.recommendation, r.recommendation_other,
               r.setup_required, r.setup_required_other, r.additional_notes,
               r.surname, r.first_name, r.middle_name, r.suffix, r.suffix_other,
               r.birthdate, r.civil_status, r.education, r.occupation,
               r.province, r.municipality, r.barangay, r.street_address,
               r.special_categories,
               r.source_info_name, r.relationship,
               r.complaint_duration, r.complaint_duration_other, r.secondary_diagnosis,
               r.other_insurance, r.other_insurance_other, r.insurance_status, r.family_history,
             r.past_medical_history, r.past_medical_history_other, r.ward_specify, r.attachments,
             r.status
         FROM hospital_incoming_referrals hir
        JOIN referrals r ON hir.referral_id = r.id
                LEFT JOIN users u ON r.created_by = u.id
        LEFT JOIN rhu_list rl ON r.rhu_id = rl.id
        WHERE hir.hospital_id = %s 
          AND (hir.discharged_at IS NOT NULL OR r.discharge_method IS NOT NULL OR hir.discharge_method IS NOT NULL)
    """

    # recent discharged (not yet assigned to RHU)
    cur.execute(all_fields_query + " AND r.rhu_id IS NULL ORDER BY COALESCE(hir.discharged_at, hir.admitted_at) DESC LIMIT 30", (hospital_id,))
    recent_discharged = cur.fetchall()

    # all discharged (limit 1000)
    cur.execute(all_fields_query + " ORDER BY COALESCE(hir.discharged_at, hir.admitted_at) DESC LIMIT 1000", (hospital_id,))
    all_discharged = cur.fetchall()

    # RHU list for modal
    cur.execute("SELECT id, name FROM rhu_list ORDER BY name")
    rhus = cur.fetchall()

    cur.close()
    return render_template("hospital_discharged_patients.html",
                           hospital=hospital,
                           hospital_id=hospital_id,
                           recent_discharged=recent_discharged,
                           all_discharged=all_discharged,
                           rhus=rhus,
                           embed_mode=embed_mode)

@app.route('/rhu/<int:rhu_id>/refer_to_hospital/<int:referral_id>', methods=['GET', 'POST'])
@app.route('/rhu/<int:rhu_id>/assign_hospital/<int:referral_id>', methods=['GET', 'POST'], endpoint='rhu_assign_hospital')
@login_required
def rhu_refer_to_hospital(rhu_id, referral_id):
    # allow RHU user to refer a referral to a hospital (matches template url_for call)
    if current_user.role != 'rhu' or getattr(current_user, "rhu_id", None) != rhu_id:
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Validate referral ownership and lock state (already referred/processed)
        cur.execute("""
            SELECT id, rhu_id, hospital_id, status, discharged_at, patient_name
            FROM referrals
            WHERE id=%s
        """, (referral_id,))
        existing_referral = cur.fetchone()

        if not existing_referral or int(existing_referral.get('rhu_id') or 0) != int(rhu_id):
            flash("Referral not found or unauthorized.", "danger")
            return redirect(url_for('rhu_my_referrals'))

        current_status = (existing_referral.get('status') or '').strip().lower()
        # Only block referrals that are currently referred/in-progress to a hospital.
        # Fully discharged referrals are not blocked by this specific rule.
        in_progress_statuses = {'assigned', 'accepted', 'admitted'}
        is_already_referred = bool(existing_referral.get('hospital_id')) and not bool(existing_referral.get('discharged_at')) and current_status in in_progress_statuses

        if is_already_referred:
            flash("This referral is already linked to a hospital and cannot be referred again.", "warning")
            return redirect(url_for('rhu_discharged_patients', tab='all-discharged'))

        if request.method == 'POST':
            target_hospital_id = request.form.get('hospital_id')
            notes = request.form.get('notes', '')

            if not target_hospital_id:
                flash("Please select a hospital.", "danger")
                return redirect(request.referrer or url_for('rhu_my_referrals'))

            try:
                cur.execute("UPDATE referrals SET hospital_id=%s, status=%s WHERE id=%s",
                            (target_hospital_id, 'assigned', referral_id))
                cur.execute("""
                    INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at)
                    VALUES (%s, %s, NOW())
                """, (referral_id, target_hospital_id))

                # Notify the receiving hospital
                try:
                    patient_name = existing_referral.get('patient_name')

                    cur.execute("SELECT name FROM rhu_list WHERE id=%s", (rhu_id,))
                    rrow = cur.fetchone() or {}
                    rhu_name = rrow.get('name') if isinstance(rrow, dict) else (rrow[0] if rrow else None)

                    title = "New RHU referral"
                    if patient_name and rhu_name:
                        message = f"Referral for {patient_name} was referred to your hospital by {rhu_name}."
                    elif patient_name:
                        message = f"Referral for {patient_name} was referred to your hospital."
                    else:
                        message = "A referral was referred to your hospital."
                    _notify_hospital_users(cur, int(target_hospital_id), int(referral_id), title, message, notif_type='assigned')
                except Exception as _notify_err:
                    print(f"DEBUG: rhu_refer_to_hospital notification error: {_notify_err}")
                mysql.connection.commit()
                flash("Referral referred to hospital.", "success")
            except Exception as e:
                mysql.connection.rollback()
                flash(f"Error referring to hospital: {e}", "danger")

            return redirect(url_for('rhu_my_referrals'))

        # GET: render selection form
        cur.execute("SELECT * FROM referrals WHERE id = %s", (referral_id,))
        referral = cur.fetchone()
        cur.execute("""
            SELECT h.id, h.name,
                   COALESCE(c.total_beds,0) AS total_beds,
                   COALESCE(c.occupied_beds,0) AS occupied_beds,
                   COALESCE(c.available_beds,0) AS available_beds,
                   COALESCE(c.emergency_beds,0) AS emergency_beds,
                   COALESCE(c.emergency_occupied,0) AS emergency_occupied,
                   COALESCE(c.icu_beds,0) AS icu_beds,
                   COALESCE(c.icu_occupied,0) AS icu_occupied,
                   COALESCE(c.ward_beds,0) AS ward_beds,
                   COALESCE(c.ward_occupied,0) AS ward_occupied,
                   CASE WHEN COALESCE(c.total_beds,0)>0 THEN ROUND((COALESCE(c.occupied_beds,0)/COALESCE(c.total_beds,1))*100,0) ELSE 0 END AS occupancy_rate
            FROM hospital_list h
            LEFT JOIN (
                SELECT hospital_id, total_beds, occupied_beds, available_beds,
                       emergency_beds, emergency_occupied,
                       icu_beds, icu_occupied,
                       ward_beds, ward_occupied
                FROM hospital_capacity
                WHERE (hospital_id, last_updated) IN (
                    SELECT hospital_id, MAX(last_updated)
                    FROM hospital_capacity
                    GROUP BY hospital_id
                )
            ) c ON h.id = c.hospital_id
            ORDER BY h.name
        """)
        hospitals = cur.fetchall()
        
        # Get RHU name for sidebar
        cur.execute("SELECT name FROM rhu_list WHERE id=%s", (current_user.rhu_id,))
        rhu_row = cur.fetchone()
        rhu_name = rhu_row['name'] if rhu_row else 'RHU'
    finally:
        cur.close()

    template_name = 'rhu_assign_hospital.html' if request.endpoint == 'rhu_assign_hospital' else 'rhu_refer_to_hospital.html'
    return render_template(template_name,
                           rhu_id=rhu_id,
                           referral=referral,
                           referral_id=referral_id,
                           hospitals=hospitals,
                           rhu=rhu_name)
# ...existing code...

# Replace/augment existing discharge route to adjust capacity and redirect to discharged page
@app.route("/hospital/<int:hospital_id>/discharge_patient", methods=["POST"])
@login_required
def discharge_patient(hospital_id):
    """Save discharge method, mark as discharged, adjust capacity, and redirect to discharged page"""
    if not _can_access_hospital_context(hospital_id):
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    referral_id = request.form.get("referral_id")
    if not referral_id:
        flash("Missing referral id for discharge.", "danger")
        return redirect(url_for("hospital_incoming", hospital_id=hospital_id))
    
    # Collect discharge method data
    discharge_method = {
        "medicine": request.form.get("medicine", ""),
        "exercise": request.form.get("exercise", ""),
        "treatment": request.form.get("treatment", ""),
        "health_teaching": request.form.get("health_teaching", ""),
        "opd": request.form.get("opd", ""),
        "diagnosis": request.form.get("diagnosis", "")
    }
    import json
    discharge_method_json = json.dumps(discharge_method)
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Check if already discharged (guard against double-updates)
        cur.execute("SELECT discharged_at FROM referrals WHERE id=%s", (referral_id,))
        ref = cur.fetchone()
        if ref and ref.get('discharged_at'):
            flash("Patient already discharged.", "info")
            return redirect(url_for('hospital_discharged_patients', hospital_id=hospital_id))

        # Get bed_type before discharge
        cur.execute("""
            SELECT bed_type FROM hospital_incoming_referrals
            WHERE referral_id = %s AND hospital_id = %s
            LIMIT 1
        """, (referral_id, hospital_id))
        hir = cur.fetchone()
        bed_type = hir.get('bed_type') if hir and hir.get('bed_type') else None
        
        if not bed_type:
            cur.execute("SELECT bed_type FROM referrals WHERE id = %s", (referral_id,))
            r = cur.fetchone()
            bed_type = r.get('bed_type') if r and r.get('bed_type') else None

        # Save discharge method to referrals
        try:
            cur.execute("UPDATE referrals SET discharge_method=%s WHERE id=%s",
                        (discharge_method_json, referral_id))
        except Exception:
            # Column might not exist, add it
            try:
                cur.execute("ALTER TABLE referrals ADD COLUMN discharge_method JSON NULL")
                cur.execute("UPDATE referrals SET discharge_method=%s WHERE id=%s",
                            (discharge_method_json, referral_id))
            except Exception:
                pass

        # Mark as discharged: set discharged_at in referrals
        cur.execute("UPDATE referrals SET discharged_at=NOW(), status=%s WHERE id=%s",
                    ("discharged", referral_id))

        # Save discharge method to hospital_incoming_referrals and set discharged_at
        try:
            cur.execute("""
                UPDATE hospital_incoming_referrals
                SET discharge_method = %s, discharged_at = NOW()
                WHERE referral_id = %s AND hospital_id = %s AND discharged_at IS NULL
            """, (discharge_method_json, referral_id, hospital_id))
        except Exception:
            pass

        # Adjust hospital_capacity: decrement occupied beds
        cur.execute("""
            SELECT id FROM hospital_capacity
            WHERE hospital_id = %s
            ORDER BY last_updated DESC
            LIMIT 1
        """, (hospital_id,))
        cap = cur.fetchone()
        
        if cap and cap.get('id'):
            cap_id = cap['id']
            if bed_type == 'icu':
                cur.execute("""
                    UPDATE hospital_capacity
                    SET icu_occupied = GREATEST(COALESCE(icu_occupied,0) - 1, 0),
                        occupied_beds = GREATEST(COALESCE(occupied_beds,0) - 1, 0),
                        last_updated = NOW()
                    WHERE id = %s
                """, (cap_id,))
            elif bed_type == 'ward':
                cur.execute("""
                    UPDATE hospital_capacity
                    SET ward_occupied = GREATEST(COALESCE(ward_occupied,0) - 1, 0),
                        occupied_beds = GREATEST(COALESCE(occupied_beds,0) - 1, 0),
                        last_updated = NOW()
                    WHERE id = %s
                """, (cap_id,))
            else:
                # emergency or unknown
                cur.execute("""
                    UPDATE hospital_capacity
                    SET emergency_occupied = GREATEST(COALESCE(emergency_occupied,0) - 1, 0),
                        occupied_beds = GREATEST(COALESCE(occupied_beds,0) - 1, 0),
                        last_updated = NOW()
                    WHERE id = %s
                """, (cap_id,))

        mysql.connection.commit()
        flash("Patient discharged successfully. Now assign to RHU.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error discharging patient: {e}", "danger")
        import traceback
        traceback.print_exc()
    finally:
        cur.close()

    # Redirect to discharged patients page (patient will now appear there)
    return redirect(url_for('hospital_discharged_patients', hospital_id=hospital_id, discharged=1))

# New route to handle actual discharge after RHU selection
@app.route("/hospital/<int:hospital_id>/complete_discharge", methods=["POST"])
@login_required
def complete_discharge(hospital_id):
    """Complete discharge by assigning to RHU and updating bed capacity"""
    if current_user.role != "hospital" or getattr(current_user, "hospital_id", None) != hospital_id:
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    referral_id = request.form.get("referral_id")
    rhu_id_raw = request.form.get("rhu_id") or request.form.get("rhu_name") or request.form.get("rhu")
    
    if not referral_id:
        flash("Missing referral id for discharge.", "danger")
        return redirect(url_for("hospital_incoming", hospital_id=hospital_id))

    if not rhu_id_raw:
        flash("Please select an RHU.", "danger")
        return redirect(url_for('hospital_refer_to_rhu', hospital_id=hospital_id, referral_id=referral_id))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Resolve RHU id (form sometimes posts name instead of numeric id)
        resolved_rhu_id = None
        try:
            resolved_rhu_id = int(rhu_id_raw)
        except Exception:
            try:
                cur.execute("SELECT id FROM rhu_list WHERE name=%s LIMIT 1", (rhu_id_raw,))
                rr = cur.fetchone()
                resolved_rhu_id = rr.get('id') if rr else None
            except Exception:
                resolved_rhu_id = None

        if not resolved_rhu_id:
            flash("Invalid RHU selected.", "danger")
            return redirect(url_for('hospital_discharged_patients', hospital_id=hospital_id))

        # Get bed_type to adjust capacity
        cur.execute("""
            SELECT bed_type FROM hospital_incoming_referrals
            WHERE referral_id = %s AND hospital_id = %s
            LIMIT 1
        """, (referral_id, hospital_id))
        hir = cur.fetchone()
        bed_type = hir.get("bed_type") if hir and hir.get("bed_type") else None

        if not bed_type:
            cur.execute("SELECT bed_type FROM referrals WHERE id = %s", (referral_id,))
            r = cur.fetchone()
            bed_type = r.get("bed_type") if r and r.get("bed_type") else None

        # Update referrals: set status to discharged, assign RHU, set discharged_at
        # Keep the discharge_method that was saved earlier
        cur.execute("UPDATE referrals SET status=%s, discharged_at=NOW(), rhu_id=%s WHERE id=%s",
                    ("discharged", resolved_rhu_id, referral_id))

        # Update hospital_incoming_referrals: set discharged_at
        cur.execute("""
            UPDATE hospital_incoming_referrals
            SET discharged_at = NOW()
            WHERE referral_id = %s AND hospital_id = %s
        """, (referral_id, hospital_id))

        # Adjust hospital_capacity
        cur.execute("""
            SELECT id FROM hospital_capacity
            WHERE hospital_id = %s
            ORDER BY last_updated DESC
            LIMIT 1
        """, (hospital_id,))
        cap = cur.fetchone()
        cap_id = cap.get("id") if cap else None

        if cap_id:
            if bed_type == "icu":
                cur.execute("""
                    UPDATE hospital_capacity
                    SET icu_occupied = GREATEST(COALESCE(icu_occupied,0) - 1, 0),
                        occupied_beds = GREATEST(COALESCE(occupied_beds,0) - 1, 0),
                        last_updated = NOW()
                    WHERE id = %s
                """, (cap_id,))
            elif bed_type == "ward":
                cur.execute("""
                    UPDATE hospital_capacity
                    SET ward_occupied = GREATEST(COALESCE(ward_occupied,0) - 1, 0),
                        occupied_beds = GREATEST(COALESCE(occupied_beds,0) - 1, 0),
                        last_updated = NOW()
                    WHERE id = %s
                """, (cap_id,))
            else:
                cur.execute("""
                    UPDATE hospital_capacity
                    SET emergency_occupied = GREATEST(COALESCE(emergency_occupied,0) - 1, 0),
                        occupied_beds = GREATEST(COALESCE(occupied_beds,0) - 1, 0),
                        last_updated = NOW()
                    WHERE id = %s
                """, (cap_id,))

        # Notify RHU that a discharged patient was assigned
        try:
            cur.execute("SELECT patient_name FROM referrals WHERE id=%s", (referral_id,))
            refrow = cur.fetchone() or {}
            patient_name = refrow.get('patient_name') if isinstance(refrow, dict) else (refrow[0] if refrow else None)

            cur.execute("SELECT name FROM hospital_list WHERE id=%s", (hospital_id,))
            hrow = cur.fetchone() or {}
            hospital_name = hrow.get('name') if isinstance(hrow, dict) else (hrow[0] if hrow else None)

            if patient_name and hospital_name:
                msg = f"Discharged patient {patient_name} was assigned to your RHU by {hospital_name}."
            elif patient_name:
                msg = f"Discharged patient {patient_name} was assigned to your RHU."
            else:
                msg = "A discharged patient was assigned to your RHU."
            _notify_rhu_users(cur, int(resolved_rhu_id), int(referral_id), msg, notif_type='discharged')
        except Exception as _notify_err:
            print(f"DEBUG: complete_discharge notification error: {_notify_err}")

        mysql.connection.commit()
        flash("Patient discharged and referred to RHU successfully.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error discharging patient: {e}", "danger")
    finally:
        cur.close()

    return redirect(url_for('hospital_discharged_patients', hospital_id=hospital_id))

# --- ACTION: ACCEPT REFERRAL ---
@app.route('/accept_referral', methods=['POST'])
@login_required
def accept_referral():
    if getattr(current_user, 'role', None) not in ('hospital', 'admin'):
        flash("Unauthorized action.", "danger")
        return redirect(url_for('login'))

    referral_id = request.form.get('referral_id')
    hospital_id = request.form.get('hospital_id') or getattr(current_user, 'hospital_id', None)
    acceptance_notes = request.form.get('acceptance_notes', '')

    if not _can_access_hospital_context(hospital_id):
        flash("Unauthorized action.", "danger")
        return redirect(url_for('login'))

    if not referral_id or not hospital_id:
        flash("Missing referral or hospital information.", "danger")
        return _redirect_hospital_incoming(hospital_id or 0)

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    accepted_ok = False
    accepted_patient_name = None
    try:
        # Get referral info to find the RHU that created it
        cur.execute("""
            SELECT r.created_by, r.patient_name, u.role, u.rhu_id
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.id = %s
        """, (referral_id,))
        referral_info = cur.fetchone()
        if referral_info:
            accepted_patient_name = referral_info.get('patient_name')
        
        # mark accepted in incoming table
        cur.execute("""
            UPDATE hospital_incoming_referrals
            SET accepted_at = NOW(), accepted_by = %s, acceptance_notes = %s
            WHERE referral_id = %s AND hospital_id = %s
        """, (current_user.id, acceptance_notes, referral_id, hospital_id))

        # update referrals status -> use 'successful' so it appears in Successful tab
        cur.execute("""
            UPDATE referrals
            SET status = 'successful'
            WHERE id = %s
        """, (referral_id,))

        # Create RHU notification if referral was created by RHU user
        if referral_info and referral_info.get('role') == 'rhu' and referral_info.get('created_by'):
            # Create notifications table if it doesn't exist
            cur.execute("""
                CREATE TABLE IF NOT EXISTS rhu_notifications (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    user_id INT NOT NULL,
                    referral_id INT NOT NULL,
                    type VARCHAR(50) DEFAULT 'accepted',
                    message TEXT,
                    is_read BOOLEAN DEFAULT FALSE,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    read_at DATETIME NULL
                )
            """)
            
            # Insert notification for RHU user
            patient_name = referral_info.get('patient_name', 'Unknown Patient')
            message = f"Your referral for {patient_name} has been accepted by the hospital"
            cur.execute("""
                INSERT INTO rhu_notifications (user_id, referral_id, type, message)
                VALUES (%s, %s, 'accepted', %s)
            """, (referral_info['created_by'], referral_id, message))

        # Reserve an emergency bed: increment emergency_occupied and total occupied_beds
        cur.execute("""
            SELECT id FROM hospital_capacity
            WHERE hospital_id = %s
            ORDER BY last_updated DESC
            LIMIT 1
        """, (hospital_id,))
        cap = cur.fetchone()
        if cap and cap.get('id'):
            cur.execute("""
                UPDATE hospital_capacity
                SET emergency_occupied = COALESCE(emergency_occupied,0) + 1,
                    occupied_beds = COALESCE(occupied_beds,0) + 1,
                    last_updated = NOW()
                WHERE id = %s
            """, (cap['id'],))
        else:
            cur.execute("""
                INSERT INTO hospital_capacity
                    (hospital_id, total_beds, occupied_beds, available_beds, last_updated)
                VALUES (%s, 0, 1, 0, NOW())
            """, (hospital_id,))

        mysql.connection.commit()
        flash("Referral accepted. Emergency bed reserved.", "success")
        accepted_ok = True
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error accepting referral: {str(e)}", "danger")
    finally:
        cur.close()

    if accepted_ok:
        return _redirect_hospital_incoming(
            hospital_id,
            accepted='1',
            referral_id=referral_id,
            patient=(accepted_patient_name or '')
        )

    return _redirect_hospital_incoming(hospital_id)

@app.route('/return_referral', methods=['POST'])
@login_required
def return_referral():
    if getattr(current_user, 'role', None) not in ('hospital', 'admin'):
        flash("Unauthorized action.", "danger")
        return redirect(url_for('login'))

    referral_id = request.form.get('referral_id')
    hospital_id = request.form.get('hospital_id') or current_user.hospital_id
    reason = request.form.get('return_reason', 'Returned by hospital')

    if not _can_access_hospital_context(hospital_id):
        flash("Unauthorized action.", "danger")
        return redirect(url_for('login'))

    returned_ok = False
    returned_patient_name = None

    if not referral_id or not hospital_id:
        flash("Missing referral or hospital information.", "danger")
        return _redirect_hospital_incoming(hospital_id or 0)

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Get referral info to determine where to route it back
        cur.execute("SELECT created_by, rhu_id, patient_name FROM referrals WHERE id = %s", (referral_id,))
        ref = cur.fetchone()
        created_by = ref['created_by'] if ref else None
        rhu_id = ref['rhu_id'] if ref else None
        patient_name = ref.get('patient_name') if ref else None

        # Determine creator's hospital (or RHU) destination
        creator_hospital_id = None
        creator_rhu_id = None
        if created_by:
            cur.execute("SELECT role, hospital_id, rhu_id FROM users WHERE id = %s", (created_by,))
            u = cur.fetchone() or {}
            creator_hospital_id = u.get('hospital_id')
            creator_rhu_id = u.get('rhu_id') if (u.get('role') == 'rhu') else None

        # If referral.rhu_id is NULL but creator is RHU, route back to that RHU
        if not rhu_id and creator_rhu_id:
            rhu_id = creator_rhu_id

        # Remove incoming record
        cur.execute("""
            DELETE FROM hospital_incoming_referrals
            WHERE referral_id = %s AND hospital_id = %s
        """, (referral_id, hospital_id))

        # Try to add return_reason column if it doesn't exist
        try:
            cur.execute("ALTER TABLE referrals ADD COLUMN return_reason TEXT NULL")
            mysql.connection.commit()
        except Exception:
            pass

        # Update referrals: route back to creator's hospital or keep rhu_id if RHU referred
        try:
            if creator_hospital_id:
                cur.execute("""
                    UPDATE referrals 
                    SET status = 'returned', hospital_id = %s, return_reason = %s, last_updated = NOW()
                    WHERE id = %s
                """, (creator_hospital_id, reason, referral_id))
            elif rhu_id:
                cur.execute("""
                    UPDATE referrals 
                    SET status = 'returned', hospital_id = NULL, return_reason = %s, last_updated = NOW()
                    WHERE id = %s
                """, (reason, referral_id))
            else:
                cur.execute("""
                    UPDATE referrals 
                    SET status = 'returned', return_reason = %s, last_updated = NOW()
                    WHERE id = %s
                """, (reason, referral_id))
        except Exception:
            # Fallback if return_reason still fails
            if creator_hospital_id:
                cur.execute("""
                    UPDATE referrals 
                    SET status = 'returned', hospital_id = %s, last_updated = NOW()
                    WHERE id = %s
                """, (creator_hospital_id, referral_id))
            elif rhu_id:
                cur.execute("""
                    UPDATE referrals 
                    SET status = 'returned', hospital_id = NULL, last_updated = NOW()
                    WHERE id = %s
                """, (referral_id,))
            else:
                cur.execute("""
                    UPDATE referrals 
                    SET status = 'returned', last_updated = NOW()
                    WHERE id = %s
                """, (referral_id,))

        # Notify destination (creator hospital or RHU)
        try:
            if creator_hospital_id:
                title = "Referral returned"
                if patient_name:
                    message = f"Returned referral for {patient_name}. Reason: {reason}"
                else:
                    message = f"A referral was returned. Reason: {reason}"
                _notify_hospital_users(cur, int(creator_hospital_id), int(referral_id), title, message, notif_type='returned')
            elif rhu_id:
                if patient_name:
                    message = f"Returned referral for {patient_name}. Reason: {reason}"
                else:
                    message = f"A referral was returned. Reason: {reason}"
                _notify_rhu_users(cur, int(rhu_id), int(referral_id), message, notif_type='returned')
        except Exception as _notify_err:
            print(f"DEBUG: return_referral notification error: {_notify_err}")

        mysql.connection.commit()
        
        # Debug: verify the update
        cur.execute("SELECT id, status, return_reason, hospital_id FROM referrals WHERE id = %s", (referral_id,))
        updated = cur.fetchone()
        print(f"\n=== DEBUG return_referral ===")
        print(f"Referral {referral_id} updated:")
        print(f"  Status: {updated.get('status') if updated else 'NOT FOUND'}")
        print(f"  Return Reason: {updated.get('return_reason') if updated else 'NOT FOUND'}")
        print(f"  Hospital ID: {updated.get('hospital_id') if updated else 'NOT FOUND'}")
        
        flash("Referral returned to sender.", "success")
        returned_ok = True
        returned_patient_name = patient_name
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error returning referral: {str(e)}", "danger")
        print(f"ERROR in return_referral: {str(e)}")
    finally:
        cur.close()

    if returned_ok:
        return _redirect_hospital_incoming(
            hospital_id,
            returned='1',
            referral_id=referral_id,
            patient=(returned_patient_name or '')
        )

    return _redirect_hospital_incoming(hospital_id)

@app.route('/update_bed_type', methods=['POST'])
@login_required
def update_bed_type():
    """
    Dual-purpose:
     - If called with referral_id -> update that referral's bed assignment and adjust hospital_capacity counts.
     - Otherwise fallback to updating hospital_bed_types (legacy behaviour).
    """
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Referral-based update (from admitted tab modal)
    referral_id = request.form.get('referral_id')
    new_bed_type = request.form.get('new_bed_type')  # 'icu' or 'ward'
    hospital_id = request.form.get('hospital_id') or getattr(current_user, 'hospital_id', None)
    tab = (request.form.get('tab') or '').strip().lower()
    if getattr(current_user, 'role', None) not in ('hospital', 'admin') or not _can_access_hospital_context(hospital_id):
        flash("Unauthorized", "danger")
        cur.close()
        return redirect(url_for('login'))

    if tab not in ('incoming', 'accepted', 'admitted', 'all'):
        tab = ''

    if referral_id and new_bed_type and new_bed_type in ('icu', 'ward'):
        try:
            # fetch incoming row for this referral at this hospital
            cur.execute("""
                SELECT id, bed_type, admitted_at
                FROM hospital_incoming_referrals
                WHERE referral_id = %s AND hospital_id = %s
                LIMIT 1
            """, (referral_id, hospital_id))
            hir = cur.fetchone()

            current_bed = None
            if hir:
                current_bed = hir.get('bed_type')
            if not current_bed:
                # fallback to referrals.bed_type if incoming row missing bed_type
                cur.execute("SELECT bed_type FROM referrals WHERE id = %s", (referral_id,))
                r = cur.fetchone()
                if r:
                    current_bed = r.get('bed_type')

            # update hospital_incoming_referrals to record new bed_type (try, ignore if column missing)
            try:
                cur.execute("""
                    UPDATE hospital_incoming_referrals
                    SET bed_type = %s
                    WHERE referral_id = %s AND hospital_id = %s
                """, (new_bed_type, referral_id, hospital_id))
            except Exception:
                # ignore if column doesn't exist
                pass

            # update referrals.bed_type if column exists
            try:
                cur.execute("UPDATE referrals SET bed_type = %s WHERE id = %s", (new_bed_type, referral_id))
            except Exception:
                pass

            # adjust hospital_capacity counts
            # get latest capacity row
            cur.execute("""
                SELECT id FROM hospital_capacity
                WHERE hospital_id = %s
                ORDER BY last_updated DESC
                LIMIT 1
            """, (hospital_id,))
            cap = cur.fetchone()
            cap_id = cap.get('id') if cap else None

            if not cap_id:
                # create baseline capacity row
                cur.execute("""
                    INSERT INTO hospital_capacity (hospital_id, total_beds, occupied_beds, available_beds, last_updated)
                    VALUES (%s, 0, 0, 0, NOW())
                """, (hospital_id,))
                # try to read last inserted id
                cap_id = cur.lastrowid if hasattr(cur, 'lastrowid') and cur.lastrowid else None
                if not cap_id:
                    cur.execute("""
                        SELECT id FROM hospital_capacity WHERE hospital_id=%s ORDER BY last_updated DESC LIMIT 1
                    """, (hospital_id,))
                    tmp = cur.fetchone()
                    cap_id = tmp.get('id') if tmp else None

            if cap_id:
                # decrement current bed type occupied where applicable
                if current_bed == 'icu':
                    cur.execute("""
                        UPDATE hospital_capacity
                        SET icu_occupied = GREATEST(COALESCE(icu_occupied,0) - 1, 0),
                            last_updated = NOW()
                        WHERE id = %s
                    """, (cap_id,))
                elif current_bed == 'ward':
                    cur.execute("""
                        UPDATE hospital_capacity
                        SET ward_occupied = GREATEST(COALESCE(ward_occupied,0) - 1, 0),
                            last_updated = NOW()
                        WHERE id = %s
                    """, (cap_id,))
                elif current_bed in (None, 'emergency'):
                    # if moving from emergency reservation, free emergency_occupied
                    cur.execute("""
                        UPDATE hospital_capacity
                        SET emergency_occupied = GREATEST(COALESCE(emergency_occupied,0) - 1, 0),
                            last_updated = NOW()
                        WHERE id = %s
                    """, (cap_id,))

                # increment new bed occupied
                if new_bed_type == 'icu':
                    cur.execute("""
                        UPDATE hospital_capacity
                        SET icu_occupied = COALESCE(icu_occupied,0) + 1, last_updated = NOW()
                        WHERE id = %s
                    """, (cap_id,))
                else:
                    cur.execute("""
                        UPDATE hospital_capacity
                        SET ward_occupied = COALESCE(ward_occupied,0) + 1, last_updated = NOW()
                        WHERE id = %s
                    """, (cap_id,))

            mysql.connection.commit()
            flash("Bed assignment updated and capacity adjusted.", "success")
        except Exception as e:
            mysql.connection.rollback()
            flash(f"Error updating bed assignment: {str(e)}", "danger")
        finally:
            cur.close()
        if tab:
            return _redirect_hospital_incoming(hospital_id, tab=tab)
        return _redirect_hospital_incoming(hospital_id)

    # Legacy behavior: update hospital_bed_types (keep existing)
    bed_type_id = request.form.get('bed_type_id')
    new_name = request.form.get('new_name')
    if not bed_type_id or not new_name:
        flash("Missing bed type information.", "danger")
        cur.close()
        return redirect(url_for('hospital_manage_beds', hospital_id=current_user.hospital_id))

    try:
        cur.execute("""
            UPDATE hospital_bed_types
            SET name = %s
            WHERE id = %s
        """, (new_name, bed_type_id))
        mysql.connection.commit()
        flash("Bed type updated.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error updating bed type: {str(e)}", "danger")
    finally:
        cur.close()

    return redirect(url_for('hospital_manage_beds', hospital_id=current_user.hospital_id))

    
@app.route('/refer_to_rhu', methods=['POST'])
@login_required
def refer_to_rhu():
    referral_id = request.form.get('referral_id')
    hospital_id = request.form.get('hospital_id') or getattr(current_user, 'hospital_id', None)
    rhu_id = request.form.get('rhu_id') or request.form.get('rhu_name') or request.form.get('rhu')

    if getattr(current_user, 'role', None) not in ('hospital', 'admin') or not _can_access_hospital_context(hospital_id):
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    if not referral_id or not hospital_id or not rhu_id:
        flash("Missing referral, hospital, or RHU information.", "danger")
        return _redirect_hospital_incoming(hospital_id or 0)

    cur = mysql.connection.cursor()
    try:
        # ensure discharged_at exists so assigned patient appears in RHU discharged page
        cur.execute("""
            UPDATE referrals
            SET status = 'discharged', rhu_id = %s,
                discharged_at = COALESCE(discharged_at, NOW())
            WHERE id = %s
        """, (rhu_id, referral_id))
        mysql.connection.commit()
        flash("Patient successfully referred to RHU for monitoring.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error referring to RHU: {e}", "danger")
    finally:
        cur.close()

    # redirect back to discharged page so table shows RHU immediately
    return _redirect_hospital_discharged(hospital_id)

@app.route('/refer_to_other_hospital', methods=['POST'])
@login_required
def refer_to_other_hospital():
    referral_id = request.form.get('referral_id')
    hospital_id = request.form.get('hospital_id')
    other_hospital_id = request.form.get('other_hospital_id') or request.form.get('target_hospital')
    notes = request.form.get('notes') or request.form.get('referral_reason')

    if getattr(current_user, 'role', None) not in ('hospital', 'admin') or not _can_access_hospital_context(hospital_id):
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    patient_name = None
    to_hospital_name = None

    if not referral_id or not hospital_id or not other_hospital_id:
        flash("Missing referral or hospital information.", "danger")
        return _redirect_hospital_incoming(hospital_id or 0)

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Best-effort: fetch patient + destination hospital name for the success modal.
        try:
            cur.execute("SELECT patient_name FROM referrals WHERE id = %s", (referral_id,))
            prow = cur.fetchone()
            patient_name = (prow or {}).get('patient_name')
        except Exception:
            patient_name = None

        try:
            cur.execute("SELECT name FROM hospital_list WHERE id = %s", (other_hospital_id,))
            hrow = cur.fetchone()
            to_hospital_name = (hrow or {}).get('name')
        except Exception:
            to_hospital_name = None

        # Add referred_to_other_hospital_at column if it doesn't exist
        try:
            cur.execute("ALTER TABLE hospital_incoming_referrals ADD COLUMN referred_to_other_hospital_at DATETIME NULL")
            mysql.connection.commit()
        except Exception:
            pass
        
        # Mark as referred to other hospital instead of deleting
        cur.execute("""
            UPDATE hospital_incoming_referrals
            SET referred_to_other_hospital_at = NOW()
            WHERE referral_id = %s AND hospital_id = %s
        """, (referral_id, hospital_id))
        
        acting_user_id = current_user.id
        if getattr(current_user, 'role', None) == 'admin':
            cur.execute("SELECT id FROM users WHERE role = 'hospital' AND hospital_id = %s ORDER BY id LIMIT 1", (hospital_id,))
            hospital_actor = cur.fetchone() or {}
            acting_user_id = hospital_actor.get('id') or current_user.id

        # Update referral to assign to another hospital but keep status as successful
        # Also update created_by to show current hospital as referrer
        cur.execute("""
            UPDATE referrals
            SET hospital_id = %s, created_by = %s
            WHERE id = %s
        """, (other_hospital_id, acting_user_id, referral_id))
        # Add to hospital_incoming_referrals
        cur.execute("""
            INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, assigned_at)
            VALUES (%s, %s, NOW())
        """, (referral_id, other_hospital_id))

        # Decrement emergency_occupied (min 0) in current hospital
        cur.execute("""
            SELECT id FROM hospital_capacity
            WHERE hospital_id = %s
            ORDER BY last_updated DESC
            LIMIT 1
        """, (hospital_id,))
        cap = cur.fetchone()
        if cap and cap.get('id'):
            cur.execute("""
                UPDATE hospital_capacity
                SET emergency_occupied = GREATEST(COALESCE(emergency_occupied,0) - 1, 0),
                    occupied_beds = GREATEST(COALESCE(occupied_beds,0) - 1, 0),
                    last_updated = NOW()
                WHERE id = %s
            """, (cap['id'],))

        mysql.connection.commit()
        flash("Referral sent to other hospital and emergency bed freed.", "success")
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error referring to other hospital: {str(e)}", "danger")
    finally:
        cur.close()

    return _redirect_hospital_incoming(
        hospital_id,
        referred_other=1,
        patient=patient_name,
        referral_id=referral_id,
        to_hospital=to_hospital_name
    )

@app.route('/hospital/<int:hospital_id>/refer_to_other/<int:referral_id>', methods=['GET'])
@login_required
def hospital_refer_to_other(hospital_id, referral_id):
    # authorization
    if not _can_access_hospital_context(hospital_id):
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    embed_mode = request.args.get('embed') == '1'

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    # fetch hospital info
    cur.execute("SELECT * FROM hospital_list WHERE id = %s", (hospital_id,))
    current_hospital = cur.fetchone()

    # fetch referral info with referrer details
    # NOTE: CONCAT() returns NULL if any arg is NULL, so build a NULL-safe name.
    cur.execute("""
        SELECT r.*,
               l.name AS rhu_name,
               ref_h.name AS hospital_name,
               NULLIF(TRIM(CONCAT(COALESCE(u.first_name,''), ' ', COALESCE(u.last_name,''))), '') AS referred_by
        FROM referrals r
        LEFT JOIN users u ON r.created_by = u.id
        LEFT JOIN rhu_list l ON r.rhu_id = l.id
        LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
        WHERE r.id = %s
    """, (referral_id,))
    referral = cur.fetchone()

    # fetch hospitals with latest capacity (exclude current hospital)
    cur.execute("""
        SELECT h.id, h.name,
               COALESCE(c.total_beds,0) AS total_beds,
               COALESCE(c.occupied_beds,0) AS occupied_beds,
               COALESCE(c.available_beds,0) AS available_beds,
               COALESCE(c.emergency_beds,0) AS emergency_beds,
               COALESCE(c.emergency_occupied,0) AS emergency_occupied,
               COALESCE(c.icu_beds,0) AS icu_beds,
               COALESCE(c.icu_occupied,0) AS icu_occupied,
               COALESCE(c.ward_beds,0) AS ward_beds,
               COALESCE(c.ward_occupied,0) AS ward_occupied,
               CASE WHEN COALESCE(c.total_beds,0)>0 THEN ROUND((COALESCE(c.occupied_beds,0)/COALESCE(c.total_beds,1))*100,0) ELSE 0 END AS occupancy_rate
        FROM hospital_list h
        LEFT JOIN (
            SELECT hospital_id, total_beds, occupied_beds, available_beds,
                   emergency_beds, emergency_occupied,
                   icu_beds, icu_occupied,
                   ward_beds, ward_occupied
            FROM hospital_capacity
            WHERE (hospital_id, last_updated) IN (
                SELECT hospital_id, MAX(last_updated)
                FROM hospital_capacity
                GROUP BY hospital_id
            )
        ) c ON h.id = c.hospital_id
        WHERE h.id != %s
        ORDER BY h.name
    """, (hospital_id,))
    hospitals = cur.fetchall()
    cur.close()

    return render_template('hospital_refer_to_other_hospital.html',
                           current_hospital=current_hospital,
                           hospital=current_hospital,
                           hospitals=hospitals,
                           referral=referral,
                           hospital_id=hospital_id,
                           embed_mode=embed_mode)

@app.route('/hospital/<int:hospital_id>/refer_to_rhu/<int:referral_id>', methods=['GET'])
@login_required
def hospital_refer_to_rhu(hospital_id, referral_id):
    if not _can_access_hospital_context(hospital_id):
        flash("Unauthorized", "danger")
        return redirect(url_for("login"))

    embed_mode = request.args.get('embed') == '1'

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("SELECT * FROM hospital_list WHERE id = %s", (hospital_id,))
        hospital = cur.fetchone()

        # Fetch full referral details so all fields render in the RHU assignment view.
        cur.execute("""
            SELECT r.*,
                   NULLIF(TRIM(CONCAT(COALESCE(u.first_name,''), ' ', COALESCE(u.last_name,''))), '') AS referred_by
            FROM referrals r
            LEFT JOIN users u ON r.created_by = u.id
            WHERE r.id = %s
        """, (referral_id,))
        referral = cur.fetchone()

        # fetch RHU list from DB
        cur.execute("SELECT id, name FROM rhu_list ORDER BY name")
        rhu_list = cur.fetchall()
    finally:
        cur.close()

    return render_template("hospital_refer_to_rhu.html",
                           hospital=hospital,
                           hospital_id=hospital_id,
                           referral=referral,
                           referral_id=referral_id,
                           rhu_list=rhu_list,
                           embed_mode=embed_mode)

@app.route('/rhu/discharged')
@login_required
def rhu_discharged_patients():
    if current_user.role != 'rhu':
        flash('Unauthorized', 'danger')
        return redirect(url_for('login'))

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Recent tab: discharged-only records
    cur.execute("""
        SELECT r.id AS referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
               r.secondary_diagnosis, r.bed_type, r.discharged_at, r.created_at, r.status,
               r.age, r.gender, r.present_address, r.patient_contact,
               r.priority_level, r.history_illness, r.allergies, r.medications,
               r.blood_pressure, r.heart_rate, r.temperature, r.bmi, r.philhealth,
               r.urgent_case, r.loc, r.skin, r.recommendation, r.setup_required,
               r.additional_notes, r.surname, r.first_name, r.middle_name, r.suffix,
               r.birthdate, r.civil_status, r.education, r.occupation, r.province,
               r.municipality, r.barangay, r.street_address, r.special_categories,
               r.source_info_name, r.relationship, r.complaint_duration, r.respiratory_rate,
               r.oxygen_saturation, r.height, r.weight, r.other_insurance, r.insurance_status,
               r.family_history, r.past_medical_history, r.ward_specify, r.attachments,
               r.email, r.extremities, r.clinical_findings, r.icd_code, r.discharge_method,
               h.name AS hospital_name
        FROM referrals r
        LEFT JOIN hospital_list h ON r.hospital_id = h.id
        WHERE r.rhu_id = %s AND r.discharged_at IS NOT NULL
        ORDER BY r.discharged_at DESC
        LIMIT 30
    """, (current_user.rhu_id,))
    recent_discharged = cur.fetchall()

    # All Discharged tab: include discharged + newly assigned referrals from RHU
    cur.execute("""
        SELECT r.id AS referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
               r.secondary_diagnosis, r.bed_type, r.discharged_at, r.created_at, r.status,
               r.age, r.gender, r.present_address, r.patient_contact,
               r.priority_level, r.history_illness, r.allergies, r.medications,
               r.blood_pressure, r.heart_rate, r.temperature, r.bmi, r.philhealth,
               r.urgent_case, r.loc, r.skin, r.recommendation, r.setup_required,
               r.additional_notes, r.surname, r.first_name, r.middle_name, r.suffix,
               r.birthdate, r.civil_status, r.education, r.occupation, r.province,
               r.municipality, r.barangay, r.street_address, r.special_categories,
               r.source_info_name, r.relationship, r.complaint_duration, r.respiratory_rate,
               r.oxygen_saturation, r.height, r.weight, r.other_insurance, r.insurance_status,
               r.family_history, r.past_medical_history, r.ward_specify, r.attachments,
               r.email, r.extremities, r.clinical_findings, r.icd_code, r.discharge_method,
               h.name AS hospital_name
        FROM referrals r
        LEFT JOIN hospital_list h ON r.hospital_id = h.id
        WHERE r.rhu_id = %s AND (r.discharged_at IS NOT NULL OR r.status = 'assigned')
        ORDER BY COALESCE(r.discharged_at, r.created_at) DESC
        LIMIT 1000
    """, (current_user.rhu_id,))
    all_discharged = cur.fetchall()

    # Get RHU name
    cur.execute("SELECT name FROM rhu_list WHERE id=%s", (current_user.rhu_id,))
    rhu_row = cur.fetchone()
    rhu_name = rhu_row['name'] if rhu_row else 'RHU' if rhu_row else 'RHU'

    cur.close()
    return render_template(
        'rhu_discharged_patients.html',
        rhu=rhu_name,
        recent_discharged=recent_discharged,
        all_discharged=all_discharged
    )


@app.route('/rhu/discharged_rows')
@login_required
def rhu_discharged_rows():
    """Lightweight HTML fragment used for polling RHU Discharged Patients without reloading the full page."""
    if current_user.role != 'rhu':
        return jsonify({'error': 'unauthorized'}), 403

    scope = (request.args.get('scope') or 'recent').strip().lower()
    limit = 30 if scope == 'recent' else 1000
    where_clause = "r.rhu_id = %s AND r.discharged_at IS NOT NULL"
    order_clause = "r.discharged_at DESC"
    if scope == 'all':
        where_clause = "r.rhu_id = %s AND (r.discharged_at IS NOT NULL OR r.status = 'assigned')"
        order_clause = "COALESCE(r.discharged_at, r.created_at) DESC"

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute(f"""
            SELECT r.id AS referral_id, r.patient_name, r.chief_complaint, r.primary_diagnosis,
                   r.secondary_diagnosis, r.bed_type, r.discharged_at, r.created_at, r.status,
                   r.age, r.gender, r.present_address, r.patient_contact,
                   r.priority_level, r.history_illness, r.allergies, r.medications,
                   r.blood_pressure, r.heart_rate, r.temperature, r.bmi, r.philhealth,
                   r.urgent_case, r.loc, r.skin, r.recommendation, r.setup_required,
                   r.additional_notes, r.surname, r.first_name, r.middle_name, r.suffix,
                   r.birthdate, r.civil_status, r.education, r.occupation, r.province,
                   r.municipality, r.barangay, r.street_address, r.special_categories,
                   r.source_info_name, r.relationship, r.complaint_duration, r.respiratory_rate,
                   r.oxygen_saturation, r.height, r.weight, r.other_insurance, r.insurance_status,
                   r.family_history, r.past_medical_history, r.ward_specify, r.attachments,
                   r.email, r.extremities, r.clinical_findings, r.icd_code, r.discharge_method,
                   h.name AS hospital_name
            FROM referrals r
            LEFT JOIN hospital_list h ON r.hospital_id = h.id
            WHERE {where_clause}
            ORDER BY {order_clause}
            LIMIT %s
        """, (current_user.rhu_id, limit))
        patients = cur.fetchall() or []

        empty_message = 'No recent discharged patients found.' if scope == 'recent' else 'No discharged patients found.'
        resp = make_response(render_template(
            '_rhu_discharged_tbody.html',
            patients=patients,
            empty_message=empty_message,
        ))
        resp.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        resp.headers['Pragma'] = 'no-cache'
        return resp
    finally:
        cur.close()

@app.route('/assign_rhu/<int:referral_id>', methods=['POST'])
@login_required
def assign_rhu(referral_id):
    """Assign selected RHU and ensure referral has discharged_at so it appears in RHU discharged list."""
    hospital_id = request.form.get('hospital_id') or getattr(current_user, 'hospital_id', None)
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'

    def _redirect_target(hid):
        return _redirect_hospital_discharged(hid)

    if getattr(current_user, 'role', None) not in ('hospital', 'admin') or not _can_access_hospital_context(hospital_id):
        if is_ajax:
            return jsonify({'success': False, 'message': 'Unauthorized'}), 403
        flash("Unauthorized", "danger")
        return _redirect_target(hospital_id or 0)

    rhu_id = request.form.get('rhu_id') or request.form.get('rhu_name') or request.form.get('rhu')

    # DEBUG logging
    print(f"DEBUG: assign_rhu called")
    print(f"  referral_id={referral_id}")
    print(f"  rhu_id={rhu_id}")
    print(f"  hospital_id={hospital_id}")
    print(f"  current_user.hospital_id={getattr(current_user, 'hospital_id', None)}")
    print(f"  form data={request.form}")

    if not rhu_id:
        if is_ajax:
            return jsonify({'success': False, 'message': 'Please select an RHU.'}), 400
        flash("Please select an RHU.", "danger")
        return _redirect_target(hospital_id or 0)

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        if not hospital_id:
            cur.execute("""
                SELECT hospital_id FROM hospital_incoming_referrals
                WHERE referral_id = %s
                ORDER BY id DESC
                LIMIT 1
            """, (referral_id,))
            hir_hospital = cur.fetchone()
            hospital_id = (hir_hospital or {}).get('hospital_id')

        # if referrals.discharged_at is missing, try to copy from hospital_incoming_referrals or set NOW()
        cur.execute("SELECT discharged_at FROM referrals WHERE id = %s", (referral_id,))
        ref_row = cur.fetchone()
        has_discharged = bool(ref_row and ref_row.get('discharged_at'))
        print(f"  ref_row={ref_row}")
        print(f"  has_discharged={has_discharged}")

        if not has_discharged:
            # try to get discharged_at from hospital_incoming_referrals for this hospital
            cur.execute("""
                SELECT discharged_at FROM hospital_incoming_referrals
                WHERE referral_id = %s AND hospital_id = %s
                LIMIT 1
            """, (referral_id, hospital_id))
            hir = cur.fetchone()
            print(f"  hir={hir}")
            if hir and hir.get('discharged_at'):
                cur.execute("""
                    UPDATE referrals
                    SET rhu_id = %s, status = %s, discharged_at = %s
                    WHERE id = %s
                """, (rhu_id, 'discharged', hir.get('discharged_at'), referral_id))
                print(f"  UPDATE 1: set rhu_id, status, discharged_at from hospital_incoming_referrals")
            else:
                # fallback: set discharged_at to NOW()
                cur.execute("""
                    UPDATE referrals
                    SET rhu_id = %s, status = %s, discharged_at = NOW()
                    WHERE id = %s
                """, (rhu_id, 'discharged', referral_id))
                print(f"  UPDATE 2: set rhu_id, status, discharged_at to NOW()")
        else:
            # already has discharged_at -> only update rhu_id and status
            cur.execute("""
                UPDATE referrals
                SET rhu_id = %s, status = %s
                WHERE id = %s
            """, (rhu_id, 'discharged', referral_id))
            print(f"  UPDATE 3: set rhu_id, status only")

        mysql.connection.commit()
        print(f"  COMMITTED successfully")
        redirect_response = _redirect_target(hospital_id or getattr(current_user, 'hospital_id', None) or 0)
        if is_ajax:
            return jsonify({
                'success': True,
                'message': 'Referral assigned to RHU.',
                'redirect_url': redirect_response.location
            })

        flash("Referral assigned to RHU. It will appear in the RHU Discharged Patients list.", "success")
    except Exception as e:
        mysql.connection.rollback()
        if is_ajax:
            return jsonify({'success': False, 'message': f'Error assigning RHU: {e}'}), 500
        flash(f"Error assigning RHU: {e}", "danger")
    finally:
        cur.close()

    # stay on hospital discharged page
    return _redirect_target(hospital_id or getattr(current_user, 'hospital_id', None) or 0)

# Safe datetime formatter for Jinja (returns empty string if value is None)
@app.template_filter('safe_dt')
def safe_datetime(value, fmt="%b %d, %Y %I:%M %p"):
    if not value:
        return ""
    # handle string values (ISO-like) returned by some DB drivers
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except Exception:
            return value
    try:
        return value.strftime(fmt)
    except Exception:
        return str(value)

# Timeago filter for Jinja
@app.template_filter('timeago')
def timeago_filter(value):
    if not value:
        return ""
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value)
        except Exception:
            return value
    try:
        now = datetime.now()
        diff = now - value
        seconds = diff.total_seconds()
        
        if seconds < 60:
            return "just now"
        elif seconds < 3600:
            minutes = int(seconds / 60)
            return f"{minutes} minute{'s' if minutes != 1 else ''} ago"
        elif seconds < 86400:
            hours = int(seconds / 3600)
            return f"{hours} hour{'s' if hours != 1 else ''} ago"
        elif seconds < 604800:
            days = int(seconds / 86400)
            return f"{days} day{'s' if days != 1 else ''} ago"
        else:
            return value.strftime("%b %d, %Y")
    except Exception:
        return str(value)

# API endpoint to get current driver assignment
@app.route('/api/driver/current-assignment')
@login_required
def get_current_driver_assignment():
    """Get current assignment for logged-in driver."""
    if current_user.role != "driver":
        return jsonify({'error': 'Unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Return the same structured payload as `driver_dashboard()` expects
        cur.execute("""
            SELECT da.*,
                   COALESCE(da.hospital_id, r.hospital_id) AS destination_hospital_id,
                   dest_h.name as hospital_name, dest_h.latitude as dest_lat, dest_h.longitude as dest_lng,
                   r.rhu_id, r.hospital_id as referral_hospital_id,
                   rhu.name as rhu_name, rhu.latitude as rhu_lat, rhu.longitude as rhu_lng,
                   ref_h.name as ref_hospital_name, ref_h.latitude as ref_hospital_lat, ref_h.longitude as ref_hospital_lng
            FROM driver_assignments da
            LEFT JOIN referrals r ON da.referral_id = r.id
            LEFT JOIN hospital_list dest_h ON dest_h.id = COALESCE(da.hospital_id, r.hospital_id)
            LEFT JOIN rhu_list rhu ON r.rhu_id = rhu.id
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            WHERE da.driver_id = %s AND da.status != 'completed'
            ORDER BY da.assigned_at DESC
            LIMIT 1
        """, (current_user.id,))
        assignment_raw = cur.fetchone()

        if not assignment_raw:
            return jsonify({'message': 'No active assignment'}), 404

        pickup_lat = assignment_raw.get('rhu_lat') or assignment_raw.get('ref_hospital_lat') or 14.1667
        pickup_lng = assignment_raw.get('rhu_lng') or assignment_raw.get('ref_hospital_lng') or 121.2000

        current_assignment = {
            'id': assignment_raw['id'],
            'referral_id': assignment_raw['referral_id'],
            'status': assignment_raw['status'],
            'assigned_at': assignment_raw['assigned_at'].strftime('%Y-%m-%d %H:%M:%S') if assignment_raw.get('assigned_at') else None,
            'patient': {
                'name': assignment_raw.get('patient_name'),
                'priority': assignment_raw.get('priority_level')
            },
            'pickupFacility': {
                'name': assignment_raw.get('pickup_location'),
                'lat': float(pickup_lat) if pickup_lat else 14.1667,
                'lng': float(pickup_lng) if pickup_lng else 121.2000
            },
            'destinationFacility': {
                'name': assignment_raw.get('hospital_name') or assignment_raw.get('destination_location'),
                'lat': float(assignment_raw.get('dest_lat') or 14.1667),
                'lng': float(assignment_raw.get('dest_lng') or 121.2000)
            }
        }

        return jsonify(current_assignment)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

# API endpoint to fetch all driver accounts
@app.route('/api/users/drivers')
@login_required
def api_get_drivers():
    """Return all users with role='driver' as JSON for the assign driver modal."""
    if current_user.role not in ('hospital', 'admin'):
        return jsonify({'error': 'Unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Prefer returning real availability based on driver_assignments.
        # If driver_assignments does not exist yet, fall back to basic list.
        try:
            # Ensure driver_locations exists (for showing last known GPS)
            try:
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS driver_locations (
                        id INT AUTO_INCREMENT PRIMARY KEY,
                        driver_id INT NOT NULL,
                        lat DOUBLE NOT NULL,
                        lng DOUBLE NOT NULL,
                        accuracy_m DOUBLE NULL,
                        heading_deg DOUBLE NULL,
                        speed_kph DOUBLE NULL,
                        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                        UNIQUE KEY uniq_driver_id (driver_id)
                    )
                """)
            except Exception:
                pass

            try:
                # Attempt query including persisted availability status
                cur.execute("""
                    SELECT 
                        u.id, u.first_name, u.last_name, u.email,
                        CONCAT(u.first_name, ' ', u.last_name) AS full_name,
                        '' AS phone_number,
                        COALESCE(u.driver_availability_status, 'active') AS availability_status,
                        CASE WHEN COALESCE(a.active_assignments, 0) = 0 THEN 'available' ELSE 'busy' END AS status,
                        COALESCE(a.active_assignments, 0) AS active_assignments,
                        COALESCE(c.total_completed, 0) AS total_completed,
                        dl.lat AS last_lat,
                        dl.lng AS last_lng,
                        dl.updated_at AS last_location_at,
                        (
                            SELECT da2.referral_id
                            FROM driver_assignments da2
                            WHERE da2.driver_id = u.id AND da2.status != 'completed'
                            ORDER BY da2.assigned_at DESC
                            LIMIT 1
                        ) AS active_referral_id
                    FROM users u
                    LEFT JOIN driver_locations dl ON dl.driver_id = u.id
                    LEFT JOIN (
                        SELECT driver_id, COUNT(*) AS active_assignments
                        FROM driver_assignments
                        WHERE status != 'completed'
                        GROUP BY driver_id
                    ) a ON u.id = a.driver_id
                    LEFT JOIN (
                        SELECT driver_id, COUNT(*) AS total_completed
                        FROM driver_assignments
                        WHERE status = 'completed'
                        GROUP BY driver_id
                    ) c ON u.id = c.driver_id
                    WHERE u.role = 'driver' AND u.is_active = 1
                    ORDER BY u.first_name, u.last_name
                """)
                drivers = cur.fetchall()
            except Exception as e2:
                # If the users table does not have driver_availability_status yet, fall back.
                print(f"WARN: api_get_drivers missing driver_availability_status column: {str(e2)}")
                cur.execute("""
                    SELECT 
                        u.id, u.first_name, u.last_name, u.email,
                        CONCAT(u.first_name, ' ', u.last_name) AS full_name,
                        '' AS phone_number,
                        'active' AS availability_status,
                        CASE WHEN COALESCE(a.active_assignments, 0) = 0 THEN 'available' ELSE 'busy' END AS status,
                        COALESCE(a.active_assignments, 0) AS active_assignments,
                        COALESCE(c.total_completed, 0) AS total_completed,
                        dl.lat AS last_lat,
                        dl.lng AS last_lng,
                        dl.updated_at AS last_location_at,
                        (
                            SELECT da2.referral_id
                            FROM driver_assignments da2
                            WHERE da2.driver_id = u.id AND da2.status != 'completed'
                            ORDER BY da2.assigned_at DESC
                            LIMIT 1
                        ) AS active_referral_id
                    FROM users u
                    LEFT JOIN driver_locations dl ON dl.driver_id = u.id
                    LEFT JOIN (
                        SELECT driver_id, COUNT(*) AS active_assignments
                        FROM driver_assignments
                        WHERE status != 'completed'
                        GROUP BY driver_id
                    ) a ON u.id = a.driver_id
                    LEFT JOIN (
                        SELECT driver_id, COUNT(*) AS total_completed
                        FROM driver_assignments
                        WHERE status = 'completed'
                        GROUP BY driver_id
                    ) c ON u.id = c.driver_id
                    WHERE u.role = 'driver' AND u.is_active = 1
                    ORDER BY u.first_name, u.last_name
                """)
                drivers = cur.fetchall()
        except Exception as e:
            print(f"WARN: api_get_drivers falling back (driver_assignments missing?): {str(e)}")
            cur.execute("""
                SELECT 
                    id, first_name, last_name, email,
                    CONCAT(first_name, ' ', last_name) AS full_name,
                    '' AS phone_number,
                    'active' AS availability_status,
                    'available' AS status,
                    0 AS active_assignments,
                    0 AS total_completed,
                    NULL AS active_referral_id
                FROM users
                WHERE role = 'driver' AND is_active = 1
                ORDER BY first_name, last_name
            """)
            drivers = cur.fetchall()

        for d in drivers or []:
            try:
                active_assignments = int(d.get('active_assignments') or 0)
                availability_status = (d.get('availability_status') or 'active').strip().lower()
                d['available'] = (availability_status == 'active') and (active_assignments == 0)
            except Exception:
                d['available'] = True

            # Format last_location_at so frontend can show it consistently
            try:
                if d.get('last_location_at'):
                    d['last_location_at'] = d['last_location_at'].strftime('%Y-%m-%d %H:%M:%S')
            except Exception:
                pass

        return jsonify(drivers)
    except Exception as e:
        print(f"ERROR in api_get_drivers: {str(e)}")
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


# API endpoint to update driver availability status (Active/Maintenance/Break/Offline)
@app.route('/api/driver/status', methods=['POST'])
@login_required
def api_update_driver_status():
    """Update current driver's availability status for assign-driver listing."""
    if getattr(current_user, 'role', None) != 'driver':
        return jsonify({'error': 'Unauthorized'}), 403

    payload = request.get_json(silent=True) or {}
    status = (payload.get('status') or '').strip().lower()
    valid = {'active', 'maintenance', 'break', 'offline'}
    if status not in valid:
        return jsonify({'error': 'Invalid status', 'valid': sorted(list(valid))}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Lock availability status changes while driver has an active assignment
        try:
            cur.execute(
                "SELECT COUNT(*) AS c FROM driver_assignments WHERE driver_id=%s AND status != 'completed'",
                (current_user.id,)
            )
            row = cur.fetchone() or {}
            if int(row.get('c') or 0) > 0:
                return jsonify({'error': 'You cannot change availability status while you have an active referral.'}), 409
        except Exception:
            # If driver_assignments table does not exist yet, do not block.
            pass

        try:
            cur.execute("UPDATE users SET driver_availability_status=%s WHERE id=%s", (status, current_user.id))
        except Exception:
            # Column might not exist yet
            try:
                cur.execute("ALTER TABLE users ADD COLUMN driver_availability_status VARCHAR(20) DEFAULT 'active'")
                mysql.connection.commit()
            except Exception:
                pass
            # Keep backward-compatible default behavior for existing rows
            try:
                cur.execute("UPDATE users SET driver_availability_status='active' WHERE driver_availability_status IS NULL")
                mysql.connection.commit()
            except Exception:
                pass
            cur.execute("UPDATE users SET driver_availability_status=%s WHERE id=%s", (status, current_user.id))

        mysql.connection.commit()
        return jsonify({'success': True, 'status': status})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

# API endpoint to fetch driver information by ID
@app.route('/api/driver/<int:driver_id>/info')
@login_required
def api_get_driver_info(driver_id):
    """Return driver information by ID for tracking modal."""
    if current_user.role not in ('hospital', 'admin', 'driver'):
        return jsonify({'error': 'Unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            SELECT id, first_name, last_name, email,
                   CONCAT(first_name, ' ', last_name) AS full_name,
                   '' AS phone_number
            FROM users 
            WHERE id = %s AND role = 'driver' AND is_active = 1
        """, (driver_id,))
        driver = cur.fetchone()
        
        if driver:
            return jsonify(driver)
        else:
            return jsonify({'error': 'Driver not found'}), 404
    except Exception as e:
        print(f"ERROR in api_get_driver_info: {str(e)}")
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


# ---------------------- Driver Live Location (GPS) ----------------------

# Reverse geocoding (lat/lng -> human-readable address)
# Uses OpenStreetMap Nominatim. Best-effort only; falls back gracefully if unavailable.
_REVERSE_GEOCODE_CACHE = {}
_REVERSE_GEOCODE_TTL_S = 10 * 60
_REVERSE_GEOCODE_LAST_CALL_AT = 0.0

_FORWARD_GEOCODE_CACHE = {}
_FORWARD_GEOCODE_TTL_S = 24 * 60 * 60
_FORWARD_GEOCODE_LAST_CALL_AT = 0.0


def _haversine_km(lat1, lng1, lat2, lng2):
    try:
        lat1 = float(lat1)
        lng1 = float(lng1)
        lat2 = float(lat2)
        lng2 = float(lng2)
    except Exception:
        return None

    # Earth radius in km
    r = 6371.0088
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)

    a = math.sin(dphi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2) ** 2
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return r * c


def _forward_geocode_latlng(address_text):
    """Best-effort forward geocode (address -> lat/lng). Returns (lat, lng) or (None, None)."""
    if not address_text:
        return None, None
    address_text = str(address_text).strip()
    if not address_text:
        return None, None

    cache_key = address_text.lower()
    now = time.time()
    hit = _FORWARD_GEOCODE_CACHE.get(cache_key)
    if hit and isinstance(hit, dict) and (now - float(hit.get('ts', 0) or 0) < _FORWARD_GEOCODE_TTL_S):
        return hit.get('lat'), hit.get('lng')

    global _FORWARD_GEOCODE_LAST_CALL_AT
    try:
        if now - float(_FORWARD_GEOCODE_LAST_CALL_AT or 0) < 1.0:
            return None, None
    except Exception:
        pass

    try:
        import json as _json
        import urllib.parse as _urlparse
        import urllib.request as _urlrequest

        params = {
            'q': address_text,
            'format': 'jsonv2',
            'limit': '1',
        }
        url = 'https://nominatim.openstreetmap.org/search?' + _urlparse.urlencode(params)
        req = _urlrequest.Request(url, headers={
            'User-Agent': 'PHO-Patient-Referral-System/1.0',
            'Accept': 'application/json',
        })

        try:
            _FORWARD_GEOCODE_LAST_CALL_AT = now
        except Exception:
            pass

        with _urlrequest.urlopen(req, timeout=8) as resp:
            body = resp.read().decode('utf-8', errors='replace')
        data = _json.loads(body) if body else []
        first = data[0] if isinstance(data, list) and data else None
        if not isinstance(first, dict):
            return None, None

        lat = first.get('lat')
        lng = first.get('lon')
        try:
            lat = float(lat)
            lng = float(lng)
        except Exception:
            return None, None

        _FORWARD_GEOCODE_CACHE[cache_key] = {'lat': lat, 'lng': lng, 'ts': now}
        return lat, lng
    except Exception:
        return None, None


def _format_nominatim_address(addr_obj, display_name):
    try:
        if isinstance(addr_obj, dict):
            locality = addr_obj.get('city') or addr_obj.get('town') or addr_obj.get('village') or addr_obj.get('municipality')
            parts = [
                addr_obj.get('house_number'),
                addr_obj.get('road'),
                addr_obj.get('neighbourhood') or addr_obj.get('suburb'),
                locality,
                addr_obj.get('state'),
                addr_obj.get('postcode'),
            ]
            parts = [p.strip() for p in parts if isinstance(p, str) and p.strip()]

            # De-duplicate adjacent repeats
            compact = []
            for p in parts:
                if not compact or compact[-1].lower() != p.lower():
                    compact.append(p)

            if compact:
                return ', '.join(compact)
    except Exception:
        pass
    return display_name


def _reverse_geocode_address(lat, lng):
    """Best-effort reverse geocode; returns a string address or None."""
    try:
        lat = float(lat)
        lng = float(lng)
    except Exception:
        return None

    # Round to reduce churn & respect upstream rate limits
    cache_key = f"{round(lat, 4)},{round(lng, 4)}"
    try:
        now = time.time()
    except Exception:
        now = 0

    hit = _REVERSE_GEOCODE_CACHE.get(cache_key)
    if hit and isinstance(hit, dict) and hit.get('address') and (now - float(hit.get('ts', 0) or 0) < _REVERSE_GEOCODE_TTL_S):
        return hit.get('address')

    # Global throttle (Nominatim is rate-limited). If we called too recently,
    # avoid hammering and just return None for now.
    global _REVERSE_GEOCODE_LAST_CALL_AT
    try:
        if now and (now - float(_REVERSE_GEOCODE_LAST_CALL_AT or 0) < 1.0):
            return None
    except Exception:
        pass

    try:
        import json as _json
        import urllib.parse as _urlparse
        import urllib.request as _urlrequest

        params = {
            'format': 'jsonv2',
            'lat': str(lat),
            'lon': str(lng),
            'zoom': '18',
            'addressdetails': '1',
        }
        url = 'https://nominatim.openstreetmap.org/reverse?' + _urlparse.urlencode(params)
        req = _urlrequest.Request(url, headers={
            'User-Agent': 'PHO-Patient-Referral-System/1.0',
            'Accept': 'application/json',
        })

        try:
            _REVERSE_GEOCODE_LAST_CALL_AT = now
        except Exception:
            pass

        with _urlrequest.urlopen(req, timeout=6) as resp:
            body = resp.read().decode('utf-8', errors='replace')
        data = _json.loads(body) if body else {}

        display_name = (data.get('display_name') or '').strip()
        addr_obj = data.get('address')
        address = (_format_nominatim_address(addr_obj, display_name) or '').strip() or None

        if address:
            _REVERSE_GEOCODE_CACHE[cache_key] = {'address': address, 'ts': now}
        return address
    except Exception:
        return None

@app.route('/api/driver/location', methods=['POST'])
@login_required
def api_update_driver_location():
    """Store the current driver's latest GPS location (called from driver dashboard)."""
    if getattr(current_user, 'role', None) != 'driver':
        return jsonify({'error': 'Unauthorized'}), 403

    payload = request.get_json(silent=True) or {}
    lat = payload.get('lat')
    lng = payload.get('lng')
    accuracy = payload.get('accuracy')
    heading = payload.get('heading')
    speed_kph = payload.get('speed_kph')

    try:
        lat = float(lat)
        lng = float(lng)
    except Exception:
        return jsonify({'error': 'Invalid lat/lng'}), 400

    # Basic sanity bounds
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lng <= 180.0):
        return jsonify({'error': 'Invalid lat/lng range'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Create table if missing
        cur.execute("""
            CREATE TABLE IF NOT EXISTS driver_locations (
                id INT AUTO_INCREMENT PRIMARY KEY,
                driver_id INT NOT NULL,
                lat DOUBLE NOT NULL,
                lng DOUBLE NOT NULL,
                accuracy_m DOUBLE NULL,
                heading_deg DOUBLE NULL,
                speed_kph DOUBLE NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uniq_driver_id (driver_id)
            )
        """)

        cur.execute(
            """
            INSERT INTO driver_locations (driver_id, lat, lng, accuracy_m, heading_deg, speed_kph)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON DUPLICATE KEY UPDATE
                lat=VALUES(lat),
                lng=VALUES(lng),
                accuracy_m=VALUES(accuracy_m),
                heading_deg=VALUES(heading_deg),
                speed_kph=VALUES(speed_kph),
                updated_at=NOW()
            """,
            (
                current_user.id,
                lat,
                lng,
                float(accuracy) if accuracy is not None and str(accuracy) != '' else None,
                float(heading) if heading is not None and str(heading) != '' else None,
                float(speed_kph) if speed_kph is not None and str(speed_kph) != '' else None,
            )
        )

        mysql.connection.commit()
        return jsonify({'success': True})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/api/driver/<int:driver_id>/location', methods=['GET'])
@login_required
def api_get_driver_location(driver_id):
    """Get the latest stored GPS location for a driver (used by hospital incoming Assign Driver)."""
    # Allow hospital/admin; allow driver to see own location
    if getattr(current_user, 'role', None) not in ('hospital', 'admin', 'driver'):
        return jsonify({'error': 'Unauthorized'}), 403
    if getattr(current_user, 'role', None) == 'driver' and int(current_user.id) != int(driver_id):
        return jsonify({'error': 'Unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Ensure table exists so query doesn't explode in fresh DBs
        cur.execute("""
            CREATE TABLE IF NOT EXISTS driver_locations (
                id INT AUTO_INCREMENT PRIMARY KEY,
                driver_id INT NOT NULL,
                lat DOUBLE NOT NULL,
                lng DOUBLE NOT NULL,
                accuracy_m DOUBLE NULL,
                heading_deg DOUBLE NULL,
                speed_kph DOUBLE NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uniq_driver_id (driver_id)
            )
        """)

        cur.execute(
            """
            SELECT driver_id, lat, lng, accuracy_m, heading_deg, speed_kph, updated_at
            FROM driver_locations
            WHERE driver_id=%s
            LIMIT 1
            """,
            (driver_id,)
        )
        row = cur.fetchone()
        if not row:
            return jsonify({'error': 'No location yet'}), 404

        # Add best-effort human-readable address
        try:
            row['address'] = _reverse_geocode_address(row.get('lat'), row.get('lng'))
        except Exception:
            row['address'] = None

        # Format datetime as ISO string
        try:
            if row.get('updated_at'):
                row['updated_at'] = row['updated_at'].strftime('%Y-%m-%d %H:%M:%S')
        except Exception:
            pass

        return jsonify(row)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/api/hospital/referral/<int:referral_id>/driver-metrics', methods=['POST'])
@login_required
def api_driver_metrics_for_referral(referral_id):
    """Compute distance/ETA from driver current GPS -> referral pickup location."""
    if getattr(current_user, 'role', None) not in ('hospital', 'admin'):
        return jsonify({'error': 'Unauthorized'}), 403

    payload = request.get_json(silent=True) or {}
    driver_ids = payload.get('driver_ids') or []
    if not isinstance(driver_ids, list) or not driver_ids:
        return jsonify({'error': 'Missing driver_ids'}), 400

    driver_ids = [int(x) for x in driver_ids if str(x).strip().isdigit()]
    if not driver_ids:
        return jsonify({'error': 'Missing driver_ids'}), 400

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Get referral context
        try:
            cur.execute(
                """
                SELECT id, rhu_id, created_by,
                       street_address, barangay, municipality, province,
                       present_address, patient_address
                FROM referrals
                WHERE id=%s
                LIMIT 1
                """,
                (referral_id,)
            )
            referral = cur.fetchone()
        except Exception:
            # Some DBs may not have patient_address
            cur.execute(
                """
                SELECT id, rhu_id, created_by,
                       street_address, barangay, municipality, province,
                       present_address
                FROM referrals
                WHERE id=%s
                LIMIT 1
                """,
                (referral_id,)
            )
            referral = cur.fetchone() or {}
            referral['patient_address'] = None

        if not referral:
            return jsonify({'error': 'Referral not found'}), 404

        pickup_lat = None
        pickup_lng = None

        # Preferred: RHU coordinates (if referral came from RHU)
        rhu_id = referral.get('rhu_id')
        if rhu_id:
            cur.execute("SELECT latitude, longitude FROM rhu_list WHERE id=%s LIMIT 1", (rhu_id,))
            rhu = cur.fetchone() or {}
            pickup_lat = rhu.get('latitude')
            pickup_lng = rhu.get('longitude')

        # Next: referring hospital coordinates (if created by hospital user)
        if (pickup_lat is None or pickup_lng is None) and referral.get('created_by'):
            cur.execute("SELECT role, hospital_id FROM users WHERE id=%s LIMIT 1", (referral.get('created_by'),))
            creator = cur.fetchone() or {}
            if creator.get('role') == 'hospital' and creator.get('hospital_id'):
                cur.execute(
                    "SELECT latitude, longitude FROM hospital_list WHERE id=%s LIMIT 1",
                    (creator.get('hospital_id'),)
                )
                h = cur.fetchone() or {}
                pickup_lat = h.get('latitude')
                pickup_lng = h.get('longitude')

        # Fallback: geocode home/present address
        if pickup_lat is None or pickup_lng is None:
            parts = []
            for key in ('street_address', 'barangay', 'municipality', 'province'):
                val = referral.get(key)
                if isinstance(val, str) and val.strip():
                    parts.append(val.strip())

            if not parts:
                val = referral.get('patient_address') or referral.get('present_address')
                if isinstance(val, str) and val.strip():
                    parts.append(val.strip())

            address_text = ', '.join(parts)
            if address_text:
                if 'philippines' not in address_text.lower():
                    address_text = address_text + ', Philippines'
                pickup_lat, pickup_lng = _forward_geocode_latlng(address_text)

        if pickup_lat is None or pickup_lng is None:
            return jsonify({'error': 'Pickup location not resolvable'}), 422

        # Get driver latest locations
        placeholders = ','.join(['%s'] * len(driver_ids))
        cur.execute(
            f"""
            SELECT driver_id, lat, lng, speed_kph
            FROM driver_locations
            WHERE driver_id IN ({placeholders})
            """,
            tuple(driver_ids),
        )
        loc_rows = cur.fetchall() or []
        loc_map = {int(r['driver_id']): r for r in loc_rows if r and r.get('driver_id') is not None}

        results = []
        for did in driver_ids:
            row = loc_map.get(int(did))
            if not row:
                results.append({'driver_id': int(did), 'distance_km': None, 'eta_min': None})
                continue

            dkm = _haversine_km(row.get('lat'), row.get('lng'), pickup_lat, pickup_lng)
            if dkm is None:
                results.append({'driver_id': int(did), 'distance_km': None, 'eta_min': None})
                continue

            # Estimate speed: use reported speed if sane; else assume 30 kph
            speed = row.get('speed_kph')
            try:
                speed = float(speed)
            except Exception:
                speed = 0.0
            if not (5.0 <= speed <= 120.0):
                speed = 30.0

            eta_min = int(math.ceil((dkm / speed) * 60.0)) if speed > 0 else None
            if eta_min is not None and eta_min < 1:
                eta_min = 1

            results.append({'driver_id': int(did), 'distance_km': round(dkm, 1), 'eta_min': eta_min})

        return jsonify({'success': True, 'pickup': {'lat': float(pickup_lat), 'lng': float(pickup_lng)}, 'metrics': results})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/debug/my-location')
@login_required
def debug_my_location():
    """Debug endpoint: show the latest stored GPS location for the logged-in driver."""
    if getattr(current_user, 'role', None) != 'driver':
        return jsonify({'error': 'Unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS driver_locations (
                id INT AUTO_INCREMENT PRIMARY KEY,
                driver_id INT NOT NULL,
                lat DOUBLE NOT NULL,
                lng DOUBLE NOT NULL,
                accuracy_m DOUBLE NULL,
                heading_deg DOUBLE NULL,
                speed_kph DOUBLE NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE KEY uniq_driver_id (driver_id)
            )
        """)

        cur.execute(
            """
            SELECT driver_id, lat, lng, accuracy_m, heading_deg, speed_kph, updated_at
            FROM driver_locations
            WHERE driver_id=%s
            LIMIT 1
            """,
            (current_user.id,)
        )
        row = cur.fetchone()
        if not row:
            return jsonify({'driver_id': current_user.id, 'location': None}), 200

        try:
            if row.get('updated_at'):
                row['updated_at'] = row['updated_at'].strftime('%Y-%m-%d %H:%M:%S')
        except Exception:
            pass

        return jsonify(row)
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

# API endpoint to update driver assignment status
@app.route('/api/driver/assignment/status', methods=['POST'])
@login_required
def update_driver_assignment_status():
    """Update driver assignment status from driver dashboard."""
    if current_user.role != "driver":
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = request.get_json()
    assignment_id = data.get('assignment_id')
    new_status = data.get('status')
    
    if not assignment_id or not new_status:
        return jsonify({'error': 'Missing assignment_id or status'}), 400
    
    valid_statuses = ['assigned', 'on_the_way', 'arrived', 'transporting', 'completed']
    if new_status not in valid_statuses:
        return jsonify({'error': 'Invalid status'}), 400
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Update assignment status
        if new_status == 'completed':
            cur.execute("""
                UPDATE driver_assignments 
                SET status = %s, completed_at = NOW(), updated_at = NOW()
                WHERE id = %s AND driver_id = %s
            """, (new_status, assignment_id, current_user.id))
        else:
            cur.execute("""
                UPDATE driver_assignments 
                SET status = %s, updated_at = NOW()
                WHERE id = %s AND driver_id = %s
            """, (new_status, assignment_id, current_user.id))
        
        mysql.connection.commit()
        return jsonify({'success': True, 'message': f'Status updated to {new_status}'})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


@app.route('/api/driver/completed-assignments', methods=['GET'])
@login_required
def get_driver_completed_assignments():
    """Return completed assignments for the logged-in driver."""
    if current_user.role != "driver":
        return jsonify({'error': 'Unauthorized'}), 403

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Keep it simple: use values stored on driver_assignments.
        cur.execute("""
            SELECT
                id,
                referral_id,
                patient_name,
                pickup_location,
                destination_location,
                status,
                assigned_at,
                completed_at
            FROM driver_assignments
            WHERE driver_id = %s AND status = 'completed'
            ORDER BY COALESCE(completed_at, assigned_at) DESC
            LIMIT 100
        """, (current_user.id,))
        rows = cur.fetchall() or []

        results = []
        for r in rows:
            try:
                assigned_at = r.get('assigned_at')
                completed_at = r.get('completed_at')
                assigned_at_str = assigned_at.strftime('%Y-%m-%d %H:%M:%S') if assigned_at else None
                completed_at_str = completed_at.strftime('%Y-%m-%d %H:%M:%S') if completed_at else None
            except Exception:
                assigned_at_str = None
                completed_at_str = None

            results.append({
                'id': r.get('id'),
                'referral_id': r.get('referral_id'),
                'patient_name': r.get('patient_name'),
                'pickup_location': r.get('pickup_location'),
                'destination_location': r.get('destination_location'),
                'status': r.get('status'),
                'assigned_at': assigned_at_str,
                'completed_at': completed_at_str,
            })

        return jsonify({'items': results})
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

@app.route('/api/driver-assignment/<referral_id>/status', methods=['GET'])
def get_driver_assignment_status(referral_id):
    """Get current driver assignment status for a referral."""
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Query the current status from driver_assignments table
        cur.execute("""
            SELECT da.status
            FROM driver_assignments da
            WHERE da.referral_id = %s
            ORDER BY da.created_at DESC
            LIMIT 1
        """, (referral_id,))
        
        result = cur.fetchone()
        if result:
            return jsonify({'status': result['status']})
        else:
            return jsonify({'status': 'assigned'}), 200  # Default status
    except Exception as e:
        print(f"Error fetching assignment status: {str(e)}")
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

# API endpoint to mark notification as read
@app.route('/api/notifications/mark-read', methods=['POST'])
@login_required
def mark_notification_read():
    """Mark a notification as read and update the count."""
    if current_user.role != "hospital":
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = request.get_json()
    referral_id = data.get('referral_id')
    
    if not referral_id:
        return jsonify({'error': 'Missing referral_id'}), 400
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        _ensure_notifications_table(cur)
        cur.execute(
            "UPDATE notifications SET is_read=TRUE, read_at=NOW() WHERE user_id=%s AND referral_id=%s",
            (current_user.id, referral_id)
        )
        mysql.connection.commit()
        return jsonify({'success': True})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()


# API endpoint to mark ALL notifications for current user as read (admin-friendly)
@app.route('/api/notifications/mark-all-read', methods=['POST'])
@login_required
def mark_all_notifications_read():
    """Mark all notifications for current user as read."""
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        _ensure_notifications_table(cur)
        cur.execute("UPDATE notifications SET is_read=TRUE, read_at=NOW() WHERE user_id=%s AND is_read=FALSE", (current_user.id,))
        mysql.connection.commit()
        return jsonify({'success': True})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

@app.route('/assign_driver', methods=['POST'])
@login_required
def assign_driver():
    """
    Assigns a driver to a hospital incoming referral and creates assignment for driver dashboard.
    Expected form fields: referral_id, driver_id, hospital_id (optional).
    """
    # Only hospital users or admins may assign drivers
    if getattr(current_user, "role", None) not in ("hospital", "admin"):
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    referral_id = request.form.get('referral_id')
    driver_id = request.form.get('driver_id')
    hospital_id = request.form.get('hospital_id') or getattr(current_user, "hospital_id", None) 

    if not _can_access_hospital_context(hospital_id):
        flash("Unauthorized", "danger")
        return redirect(url_for('login'))

    if not referral_id or not driver_id or not hospital_id:
        flash("Missing referral, driver, or hospital information.", "danger")
        return _redirect_hospital_incoming(hospital_id or 0, tab='accepted')

    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Get referral and patient details
        cur.execute("""
            SELECT r.*, 
                   dest_h.name as hospital_name,
                   rhu.name as rhu_name,
                   ref_h.name as referring_hospital_name
            FROM referrals r
            LEFT JOIN hospital_list dest_h ON r.hospital_id = dest_h.id
            LEFT JOIN rhu_list rhu ON r.rhu_id = rhu.id
            LEFT JOIN users u ON r.created_by = u.id
            LEFT JOIN hospital_list ref_h ON u.hospital_id = ref_h.id
            WHERE r.id = %s
        """, (referral_id,))
        referral = cur.fetchone()
        
        if not referral:
            flash("Referral not found.", "danger")
            return _redirect_hospital_incoming(hospital_id or 0, tab='accepted')

        # Driver must be marked Active to be assignable (maintenance/break/offline are not assignable)
        try:
            cur.execute("SELECT COALESCE(driver_availability_status, 'active') AS s FROM users WHERE id=%s", (driver_id,))
            ds = cur.fetchone()
            driver_availability_status = (ds.get('s') if ds else 'active')
            if str(driver_availability_status).strip().lower() != 'active':
                flash("Selected driver is not Active (Maintenance/Break/Offline). Please choose another driver.", "danger")
                return _redirect_hospital_incoming(hospital_id or 0, tab='accepted')
        except Exception as e:
            # If column doesn't exist yet, keep backward-compatible behavior.
            print(f"WARN: Could not check driver_availability_status: {str(e)}")

        # Prevent assigning a driver who is already assigned to another active referral
        # (Allow if it's the same referral to support re-assign / retry flows.)
        try:
            cur.execute("""
                SELECT referral_id, status
                FROM driver_assignments
                WHERE driver_id = %s AND status != 'completed' AND referral_id != %s
                ORDER BY assigned_at DESC
                LIMIT 1
            """, (driver_id, referral_id))
            busy_assignment = cur.fetchone()
            if busy_assignment:
                flash("Selected driver is not available (already assigned to another referral). Please choose another driver.", "danger")
                return _redirect_hospital_incoming(hospital_id or 0, tab='accepted')
        except Exception as e:
            # If driver_assignments table doesn't exist yet, the assignment insert below will create it.
            print(f"WARN: Could not check driver availability (driver_assignments missing?): {str(e)}")

        # Update hospital_incoming_referrals with driver assignment
        try:
            cur.execute("""
                UPDATE hospital_incoming_referrals
                SET driver_id=%s, driver_assigned_at=NOW(), driver_assigned_by=%s
                WHERE referral_id=%s AND hospital_id=%s
            """, (driver_id, current_user.id, referral_id, hospital_id))
            if cur.rowcount == 0:
                cur.execute("""
                    INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, driver_id, assigned_at, driver_assigned_at)
                    VALUES (%s, %s, %s, NOW(), NOW())
                """, (referral_id, hospital_id, driver_id))
        except Exception:
            # Add columns if they don't exist
            try:
                cur.execute("ALTER TABLE hospital_incoming_referrals ADD COLUMN driver_id INT NULL")
                cur.execute("ALTER TABLE hospital_incoming_referrals ADD COLUMN driver_assigned_at DATETIME NULL")
                cur.execute("ALTER TABLE hospital_incoming_referrals ADD COLUMN driver_assigned_by INT NULL")
                mysql.connection.commit()
            except Exception:
                pass
            # Retry the update/insert
            cur.execute("""
                UPDATE hospital_incoming_referrals
                SET driver_id=%s, driver_assigned_at=NOW(), driver_assigned_by=%s
                WHERE referral_id=%s AND hospital_id=%s
            """, (driver_id, current_user.id, referral_id, hospital_id))
            if cur.rowcount == 0:
                cur.execute("""
                    INSERT INTO hospital_incoming_referrals (referral_id, hospital_id, driver_id, assigned_at, driver_assigned_at)
                    VALUES (%s, %s, %s, NOW(), NOW())
                """, (referral_id, hospital_id, driver_id))

        # Create driver assignment table if it doesn't exist
        try:
            cur.execute("""
                CREATE TABLE IF NOT EXISTS driver_assignments (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    driver_id INT NOT NULL,
                    referral_id INT NOT NULL,
                    hospital_id INT NOT NULL,
                    patient_name VARCHAR(255) NOT NULL,
                    pickup_location VARCHAR(255),
                    destination_location VARCHAR(255),
                    priority_level ENUM('good', 'serious', 'critical') DEFAULT 'good',
                    status ENUM('assigned', 'on_the_way', 'arrived', 'transporting', 'completed') DEFAULT 'assigned',
                    assigned_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    completed_at DATETIME NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
                )
            """)
            mysql.connection.commit()
        except Exception:
            pass

        # Insert assignment for driver dashboard
        pickup_location = referral.get('rhu_name') or referral.get('referring_hospital_name') or 'Unknown Location'
        
        # Get destination hospital from referral.hospital_id (where patient will be transferred)
        destination_hospital_id = referral.get('hospital_id') or hospital_id
        cur.execute("SELECT name FROM hospital_list WHERE id = %s", (destination_hospital_id,))
        hospital_info = cur.fetchone()
        destination_location = hospital_info['name'] if hospital_info else f"Hospital (ID: {destination_hospital_id})"
        
        # Check if assignment already exists to avoid duplicates
        cur.execute("""
            SELECT id FROM driver_assignments 
            WHERE driver_id = %s AND referral_id = %s AND status != 'completed'
        """, (driver_id, referral_id))
        existing = cur.fetchone()
        
        if not existing:
            cur.execute("""
                INSERT INTO driver_assignments 
                (driver_id, referral_id, hospital_id, patient_name, pickup_location, destination_location, priority_level, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'assigned')
            """, (driver_id, referral_id, hospital_id, referral['patient_name'], pickup_location, destination_location, referral.get('priority_level', 'good')))
        else:
            # Update existing assignment
            cur.execute("""
                UPDATE driver_assignments 
                SET hospital_id = %s, patient_name = %s, pickup_location = %s, destination_location = %s, 
                    priority_level = %s, status = 'assigned', assigned_at = NOW()
                WHERE id = %s
            """, (hospital_id, referral['patient_name'], pickup_location, destination_location, referral.get('priority_level', 'good'), existing['id']))

        mysql.connection.commit()
        flash("Driver assigned successfully.", "success")
        
        # Redirect back to hospital incoming page
        return _redirect_hospital_incoming(hospital_id, tab='accepted')
        
    except Exception as e:
        mysql.connection.rollback()
        flash(f"Error assigning driver: {e}", "danger")
        return _redirect_hospital_incoming(hospital_id or 0, tab='accepted')
    finally:
        cur.close()
    
    # Fallback redirect
    return _redirect_hospital_incoming(hospital_id, tab='accepted')

    return _redirect_hospital_incoming(hospital_id, tab='accepted')

# API endpoint to get RHU notifications
@app.route('/api/rhu/notifications')
@login_required
def get_rhu_notifications():
    """Get notifications for RHU user."""
    if current_user.role != "rhu":
        return jsonify({'error': 'Unauthorized'}), 403
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Get notifications for this RHU user
        cur.execute("""
            SELECT id, referral_id, type, message, is_read, created_at
            FROM rhu_notifications
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT 50
        """, (current_user.id,))
        notifications = cur.fetchall()
        
        # Count unread notifications
        cur.execute("""
            SELECT COUNT(*) as unread_count
            FROM rhu_notifications
            WHERE user_id = %s AND is_read = FALSE
        """, (current_user.id,))
        result = cur.fetchone()
        unread_count = result['unread_count'] if result else 0
        
        return jsonify({
            'notifications': notifications,
            'unread_count': unread_count
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

# API endpoint to mark RHU notification as read
@app.route('/api/rhu/notifications/mark-read', methods=['POST'])
@login_required
def mark_rhu_notification_read():
    """Mark RHU notification as read."""
    if current_user.role != "rhu":
        return jsonify({'error': 'Unauthorized'}), 403
    
    data = request.get_json()
    notification_id = data.get('notification_id')
    
    if not notification_id:
        return jsonify({'error': 'Missing notification_id'}), 400
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Mark notification as read
        cur.execute("""
            UPDATE rhu_notifications
            SET is_read = TRUE, read_at = NOW()
            WHERE id = %s AND user_id = %s
        """, (notification_id, current_user.id))
        
        mysql.connection.commit()
        
        # Get updated unread count
        cur.execute("""
            SELECT COUNT(*) as unread_count
            FROM rhu_notifications
            WHERE user_id = %s AND is_read = FALSE
        """, (current_user.id,))
        result = cur.fetchone()
        unread_count = result['unread_count'] if result else 0
        
        return jsonify({'success': True, 'unread_count': unread_count})
    except Exception as e:
        mysql.connection.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()

# Simple debug route to check if driver assignment was created
@app.route('/debug/check-assignment/<int:referral_id>')
@login_required
def debug_check_assignment(referral_id):
    """Check if assignment was created for a referral."""
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Check driver_assignments table
        cur.execute("""
            SELECT * FROM driver_assignments WHERE referral_id = %s
        """, (referral_id,))
        assignments = cur.fetchall()
        
        # Check hospital_incoming_referrals table
        cur.execute("""
            SELECT * FROM hospital_incoming_referrals WHERE referral_id = %s
        """, (referral_id,))
        incoming = cur.fetchall()
        
        return jsonify({
            'referral_id': referral_id,
            'driver_assignments': assignments,
            'hospital_incoming_referrals': incoming
        })
    except Exception as e:
        return jsonify({'error': str(e)}), 500
    finally:
        cur.close()
                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                                        
if __name__ == '__main__':
    app.run(debug=True) 