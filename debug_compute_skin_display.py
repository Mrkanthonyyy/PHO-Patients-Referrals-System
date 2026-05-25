import MySQLdb

conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
cur = conn.cursor(MySQLdb.cursors.DictCursor)

rid = 173
cur.execute("SELECT skin, extremities_other FROM referrals WHERE id = %s", (rid,))
row = cur.fetchone()
if not row:
    print(f"No referral with id {rid}")
else:
    skin_raw = row['skin'] or ''
    extremities_other = row['extremities_other'] or ''

    def parse_list(raw):
        if not raw or not raw.strip() or raw in ['[]', '[""]']:
            return []
        raw = raw.strip()
        if raw.startswith('['):
            try:
                import json
                arr = json.loads(raw)
                if isinstance(arr, list):
                    return [str(s).strip() for s in arr if str(s).strip()]
            except Exception:
                pass
        return [s.strip() for s in raw.split(',') if s.strip()]

    skin_arr = parse_list(skin_raw)
    combined_arr = skin_arr

    skin_display = 'Normal'
    if len(combined_arr) > 0:
        if ("Other" in combined_arr or "Others" in combined_arr) and extremities_other.strip():
            non_other = [x for x in combined_arr if x not in ('Other','Others')]
            skin_display = (', '.join(non_other) + (', ' if len(non_other)>0 else '')) + extremities_other.strip()
        elif ("Other" in combined_arr or "Others" in combined_arr) and len(combined_arr)>1:
            non_other2 = [x for x in combined_arr if x not in ('Other','Others')]
            skin_display = ', '.join(non_other2) if non_other2 else 'Other (no details provided)'
        else:
            skin_display = ', '.join(combined_arr)

    print('Referral ID:', rid)
    print('Skin raw:', skin_raw)
    print('Extremities other:', extremities_other)
    print('Computed Skin Display:', skin_display)

conn.close()