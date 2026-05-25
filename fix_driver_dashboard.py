# This file contains the corrected driver_dashboard route
# Replace the existing driver_dashboard route in app.py with this version

@app.route('/driver/dashboard')
@login_required
def driver_dashboard():
    if current_user.role != "driver":
        flash("Unauthorized!", "danger")
        return redirect(url_for('login'))
    
    cur = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    try:
        # Get driver info
        cur.execute("""
            SELECT phone_number, position, current_status
            FROM users
            WHERE id = %s
        """, (current_user.id,))
        driver_info = cur.fetchone()
        driver_phone = driver_info['phone_number'] if driver_info else None
        driver_position = driver_info['position'] if driver_info else None
        driver_current_status = driver_info['current_status'] if driver_info else 'available'
        
        # Get current assignment - check hospital_incoming_referrals first (most recent)
        current_assignment = None
        cur.execute("""
            SELECT hir.*, r.patient_name, r.priority_level, r.chief_complaint,
                   h.name as hospital_name
            FROM hospital_incoming_referrals hir
            JOIN referrals r ON hir.referral_id = r.id
            LEFT JOIN hospital_list h ON hir.hospital_id = h.id
            WHERE hir.driver_id = %s AND hir.admitted_at IS NULL
            ORDER BY hir.driver_assigned_at DESC
            LIMIT 1
        """, (current_user.id,))
        current_assignment = cur.fetchone()
        
        # If no assignment in incoming referrals, check driver_assignments table
        if not current_assignment:
            cur.execute("""
                SELECT da.*, h.name as hospital_name
                FROM driver_assignments da
                LEFT JOIN hospital_list h ON da.hospital_id = h.id
                WHERE da.driver_id = %s AND da.status != 'completed'
                ORDER BY da.assigned_at DESC
                LIMIT 1
            """, (current_user.id,))
            current_assignment = cur.fetchone()
        
        # Get all hospitals with coordinates for map display
        cur.execute("""
            SELECT id, name, latitude, longitude, location, contact_number
            FROM hospital_list 
            ORDER BY name ASC
        """)
        hospitals = cur.fetchall()
        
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
        
        hospitals_json = json.dumps(hospitals_data)
        current_assignment_json = json.dumps(current_assignment) if current_assignment else '{}'
        
        return render_template("driver_dashboard.html", 
                             current_assignment=current_assignment,
                             active_assignments_count=stats['active_assignments'] if stats else 0,
                             total_completed=stats['total_completed'] if stats else 0,
                             driver_phone=driver_phone,
                             driver_position=driver_position,
                             driver_current_status=driver_current_status,
                             hospitals_json=hospitals_json,
                             current_assignment_json=current_assignment_json)
    except Exception as e:
        print(f"Error loading driver dashboard: {e}")
        import json
        return render_template("driver_dashboard.html", 
                             current_assignment=None,
                             active_assignments_count=0,
                             total_completed=0,
                             driver_phone=None,
                             driver_position=None,
                             driver_current_status='available',
                             hospitals_json=json.dumps([]),
                             current_assignment_json='{}')
    finally:
        cur.close()
