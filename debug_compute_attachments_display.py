import MySQLdb

conn = MySQLdb.connect(host='localhost', user='root', passwd='', db='referral_system')
cur = conn.cursor(MySQLdb.cursors.DictCursor)

rid = 177
cur.execute("SELECT attachments FROM referrals WHERE id = %s", (rid,))
row = cur.fetchone()
if not row:
    print(f"No referral with id {rid}")
else:
    attachments = row['attachments'] or ''
    print('Attachments raw:', attachments)
    attachmentsParsed = attachments or ''
    attachmentsHtml = 'No attachments'
    if attachmentsParsed and attachmentsParsed.strip() and attachmentsParsed.lower() != 'none':
        attachmentList = []
        try:
            t = attachmentsParsed.strip()
            if t.startswith('['):
                import json
                arr = json.loads(t)
                if isinstance(arr, list):
                    attachmentList = [a.strip() for a in arr if a and str(a).strip()]
            else:
                attachmentList = [a.strip() for a in attachmentsParsed.split(',') if a.strip()]
        except Exception as e:
            attachmentList = [a.strip() for a in attachmentsParsed.split(',') if a.strip()]
        if attachmentList:
            attachmentsHtml = '\n'.join([f"/static/uploads/{a}" for a in attachmentList])
    print('Computed attachments HTML (links):')
    print(attachmentsHtml)

conn.close()