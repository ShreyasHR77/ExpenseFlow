"""Add-on API for finance modules. Imported by backend/app.py after app creation.
All data routes scope records to the logged-in session user. Admin routes require role=admin.
"""
import os, json, hashlib, secrets, urllib.parse, urllib.request, io, csv
from datetime import datetime, timedelta
from flask import Blueprint, jsonify, request, session, current_app, send_file
from database import get_db_connection

features = Blueprint("features", __name__)

def uid(): return session.get("user_id")
def db(): return get_db_connection()
def fail(message, code=400): return jsonify({"error": message}), code

def admin_required():
    if not uid(): return fail("Please log in first.",401)
    con=cur=None
    try:
        con=db(); cur=con.cursor(dictionary=True)
        cur.execute("SELECT role,is_active FROM users WHERE id=%s",(uid(),)); row=cur.fetchone()
        if not row or not row.get("is_active"): return fail("Account is inactive.",403)
        if row.get("role") != "admin": return fail("Administrator access required.",403)
        return None
    finally:
        if cur: cur.close()
        if con: con.close()

def add_audit(actor, action, target=None, details=None):
    con=cur=None
    try:
        con=db(); cur=con.cursor()
        cur.execute("INSERT INTO audit_logs(actor_user_id,target_user_id,action,details,ip_address) VALUES(%s,%s,%s,%s,%s)",
                    (actor,target,action,json.dumps(details or {}),request.remote_addr))
        con.commit()
    except Exception: current_app.logger.exception("Audit log write failed")
    finally:
        if cur: cur.close()
        if con: con.close()

# Fixed table/field allowlist prevents user-controlled SQL identifiers.
RESOURCES={
 "income":("income",["title","amount","category","source","income_date","notes"],"income_date"),
 "savings":("savings_goals",["name","target_amount","current_amount","target_date","notes","status"],"created_at"),
 "subscriptions":("subscriptions",["name","amount","billing_cycle","next_billing_date","category","active","notes"],"next_billing_date"),
 "debts":("debts",["title","debt_type","principal","outstanding","counterparty","due_date","notes","status"],"due_date"),
 "accounts":("financial_accounts",["name","account_type","institution","opening_balance","currency","active"],"created_at"),
 "calendar":("financial_events",["title","event_date","amount","event_type","notes","reminder"],"event_date")
}

def clean_payload(resource, data):
    table, fields, _=RESOURCES[resource]
    out={k:data.get(k) for k in fields if k in data}
    if not out: return None
    for k in ("amount","target_amount","current_amount","principal","outstanding","opening_balance"):
        if k in out:
            try:
                v=float(out[k])
                if v<0 or v>999999999999: return None
                out[k]=round(v,2)
            except (TypeError,ValueError): return None
    for k in ("title","name","source","category","counterparty","institution","event_type","account_type"):
        if k in out and (not isinstance(out[k],str) or not out[k].strip() or len(out[k])>120): return None
    return out

@features.route("/api/features/<resource>",methods=["GET","POST"])
def resource_collection(resource):
    if resource not in RESOURCES: return fail("Unknown resource.",404)
    if not uid(): return fail("Please log in first.",401)
    table, fields, sort=RESOURCES[resource]
    con=cur=None
    try:
        con=db(); cur=con.cursor(dictionary=True)
        if request.method=="GET":
            cur.execute(f"SELECT id,{','.join(fields)},created_at FROM {table} WHERE user_id=%s ORDER BY {sort} DESC LIMIT 500",(uid(),))
            rows=cur.fetchall()
            for row in rows:
                for k,v in list(row.items()):
                    if hasattr(v,"isoformat"): row[k]=v.isoformat()
                    elif isinstance(v, type(None)): pass
                    elif k in ("amount","target_amount","current_amount","principal","outstanding","opening_balance"): row[k]=float(v)
            return jsonify(rows)
        data=request.get_json(silent=True) or {}; values=clean_payload(resource,data)
        if not values: return fail("Enter valid details.")
        cols=list(values); sql=f"INSERT INTO {table}(user_id,{','.join(cols)}) VALUES(%s,{','.join(['%s']*len(cols))})"
        cur.execute(sql,[uid()]+[values[k] for k in cols]); con.commit()
        add_audit(uid(),f"create_{resource}",details={"record_id":cur.lastrowid})
        return jsonify({"message":"Saved successfully.","id":cur.lastrowid}),201
    except Exception:
        if con: con.rollback()
        current_app.logger.exception("Feature resource operation failed")
        return fail("Unable to process this request. Check that migration 002 has been applied.",500)
    finally:
        if cur: cur.close()
        if con: con.close()

@features.route("/api/features/<resource>/<int:item_id>",methods=["PUT","DELETE"])
def resource_item(resource,item_id):
    if resource not in RESOURCES: return fail("Unknown resource.",404)
    if not uid(): return fail("Please log in first.",401)
    table,fields,_=RESOURCES[resource]; con=cur=None
    try:
        con=db(); cur=con.cursor()
        if request.method=="DELETE":
            cur.execute(f"DELETE FROM {table} WHERE id=%s AND user_id=%s",(item_id,uid()))
        else:
            values=clean_payload(resource,request.get_json(silent=True) or {})
            if not values: return fail("Enter valid details.")
            sets=','.join(f"{k}=%s" for k in values)
            cur.execute(f"UPDATE {table} SET {sets} WHERE id=%s AND user_id=%s",list(values.values())+[item_id,uid()])
        if cur.rowcount==0: return fail("Record not found.",404)
        con.commit(); add_audit(uid(),f"{request.method.lower()}_{resource}",details={"record_id":item_id})
        return jsonify({"message":"Deleted successfully." if request.method=="DELETE" else "Updated successfully."})
    except Exception:
        if con: con.rollback()
        current_app.logger.exception("Feature item operation failed"); return fail("Unable to update record.",500)
    finally:
        if cur: cur.close()
        if con: con.close()

@features.route("/api/notifications",methods=["GET","POST"])
def notifications():
    if not uid(): return fail("Please log in first.",401)
    con=cur=None
    try:
        con=db(); cur=con.cursor(dictionary=True)
        if request.method=="GET":
            cur.execute("SELECT id,title,body,channel,read_at,created_at FROM app_notifications WHERE user_id=%s ORDER BY id DESC LIMIT 100",(uid(),))
            rows=cur.fetchall()
            for row in rows:
                for k,v in list(row.items()):
                    if hasattr(v,"isoformat"): row[k]=v.isoformat()
            return jsonify(rows)
        data=request.get_json(silent=True) or {}; nid=data.get("id")
        cur.execute("UPDATE app_notifications SET read_at=NOW() WHERE id=%s AND user_id=%s",(nid,uid())); con.commit()
        return jsonify({"message":"Notification marked as read."})
    except Exception: return fail("Unable to load notifications.",500)
    finally:
        if cur: cur.close()
        if con: con.close()

@features.route("/api/notification-preferences",methods=["GET","PUT"])
def notification_preferences():
    if not uid(): return fail("Please log in first.",401)
    con=cur=None
    try:
        con=db(); cur=con.cursor(dictionary=True)
        if request.method=="GET":
            cur.execute("SELECT * FROM notification_preferences WHERE user_id=%s",(uid(),)); row=cur.fetchone()
            return jsonify(row or {"email_enabled":1,"sms_enabled":0,"in_app_enabled":1,"budget_alerts":1,"security_alerts":1})
        data=request.get_json(silent=True) or {}; keys=["email_enabled","sms_enabled","in_app_enabled","budget_alerts","security_alerts"]
        vals=[1 if data.get(k) else 0 for k in keys]
        cur.execute("INSERT INTO notification_preferences(user_id,"+','.join(keys)+") VALUES(%s,"+','.join(['%s']*len(keys))+") ON DUPLICATE KEY UPDATE "+','.join(f"{k}=VALUES({k})" for k in keys),[uid()]+vals)
        con.commit(); return jsonify({"message":"Preferences saved."})
    except Exception: return fail("Unable to save preferences.",500)
    finally:
        if cur: cur.close()
        if con: con.close()

@features.route("/api/admin/overview",methods=["GET"])
def admin_overview():
    denied=admin_required()
    if denied: return denied
    con=cur=None
    try:
        con=db(); cur=con.cursor(dictionary=True)
        result={}
        for key,table in [("users","users"),("expenses","expenses"),("income","income"),("goals","savings_goals"),("subscriptions","subscriptions")]:
            try: cur.execute(f"SELECT COUNT(*) total FROM {table}"); result[key]=cur.fetchone()["total"]
            except Exception: result[key]=None
        cur.execute("SELECT id,name,email,role,is_active,created_at FROM users ORDER BY id DESC LIMIT 200")
        result["latest_users"]=cur.fetchall()
        for row in result["latest_users"]:
            if row.get("created_at"): row["created_at"]=row["created_at"].isoformat()
        cur.execute("SELECT id,actor_user_id,target_user_id,action,ip_address,created_at FROM audit_logs ORDER BY id DESC LIMIT 100")
        result["audit_logs"]=cur.fetchall()
        cur.execute("""SELECT le.id,le.user_id,u.name,u.email,le.auth_method,le.ip_address,
                              le.success,le.created_at
                       FROM login_events le LEFT JOIN users u ON u.id=le.user_id
                       ORDER BY le.id DESC LIMIT 100""")
        result["login_events"]=cur.fetchall()
        for row in result["login_events"]:
            if row.get("created_at"): row["created_at"]=row["created_at"].isoformat()
        for row in result["audit_logs"]:
            if row.get("created_at"): row["created_at"]=row["created_at"].isoformat()
        return jsonify(result)
    except Exception: current_app.logger.exception("Admin overview failed"); return fail("Unable to load admin overview.",500)
    finally:
        if cur: cur.close()
        if con: con.close()

@features.route("/api/admin/users/<int:target_id>",methods=["PATCH"])
def admin_update_user(target_id):
    denied=admin_required()
    if denied: return denied
    if target_id==uid(): return fail("You cannot deactivate your own admin account.")
    data=request.get_json(silent=True) or {}; active=data.get("is_active")
    if not isinstance(active,bool): return fail("is_active must be true or false.")
    con=cur=None
    try:
        con=db(); cur=con.cursor(); cur.execute("UPDATE users SET is_active=%s WHERE id=%s",(int(active),target_id))
        if not cur.rowcount: return fail("User not found.",404)
        con.commit(); add_audit(uid(),"admin_user_status",target_id,{"is_active":active})
        return jsonify({"message":"User status updated."})
    except Exception: return fail("Unable to update user.",500)
    finally:
        if cur: cur.close()
        if con: con.close()

@features.route("/api/sms/send-test",methods=["POST"])
def sms_test():
    if not uid(): return fail("Please log in first.",401)
    # Twilio REST adapter. Credentials are environment-only and never stored in source.
    sid=os.getenv("TWILIO_ACCOUNT_SID"); token=os.getenv("TWILIO_AUTH_TOKEN"); sender=os.getenv("TWILIO_FROM_NUMBER")
    data=request.get_json(silent=True) or {}; to=str(data.get("phone", ""))
    if not (sid and token and sender): return fail("SMS provider is not configured. Set TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN and TWILIO_FROM_NUMBER in .env.",503)
    if not to.startswith("+") or len(to)<9: return fail("Use an international phone number, for example +91XXXXXXXXXX.")
    body=urllib.parse.urlencode({"To":to,"From":sender,"Body":"Expense Manager test notification."}).encode()
    req=urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",data=body,headers={"Authorization":"Basic "+__import__('base64').b64encode(f"{sid}:{token}".encode()).decode(),"Content-Type":"application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req,timeout=15) as response: response.read()
        return jsonify({"message":"Test SMS accepted by the provider."})
    except Exception: current_app.logger.exception("SMS provider request failed"); return fail("SMS provider could not send the message. Check credentials, sender and destination.",502)


@features.route("/api/phone-otp/request",methods=["POST"])
def request_phone_otp():
    if not uid(): return fail("Please log in first.",401)
    data=request.get_json(silent=True) or {}; phone=str(data.get("phone", "")).strip()
    if not phone.startswith("+") or len(phone)<9 or len(phone)>20: return fail("Enter a phone number in international format, such as +91XXXXXXXXXX.")
    sid=os.getenv("TWILIO_ACCOUNT_SID"); token=os.getenv("TWILIO_AUTH_TOKEN"); sender=os.getenv("TWILIO_FROM_NUMBER")
    if not (sid and token and sender): return fail("SMS provider is not configured. Add Twilio credentials to .env.",503)
    otp=f"{secrets.randbelow(1000000):06d}"; digest=hashlib.sha256((str(uid())+":"+otp+":"+os.getenv("FLASK_SECRET_KEY","")).encode()).hexdigest()
    con=cur=None
    try:
        con=db(); cur=con.cursor()
        cur.execute("DELETE FROM phone_otps WHERE user_id=%s",(uid(),))
        cur.execute("INSERT INTO phone_otps(user_id,phone,otp_hash,expires_at) VALUES(%s,%s,%s,DATE_ADD(NOW(),INTERVAL 5 MINUTE))",(uid(),phone,digest)); con.commit()
        body=urllib.parse.urlencode({"To":phone,"From":sender,"Body":f"Your Expense Manager verification code is {otp}. It expires in 5 minutes."}).encode()
        req=urllib.request.Request(f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json",data=body,headers={"Authorization":"Basic "+__import__('base64').b64encode(f"{sid}:{token}".encode()).decode(),"Content-Type":"application/x-www-form-urlencoded"})
        with urllib.request.urlopen(req,timeout=15) as response: response.read()
        return jsonify({"message":"Verification code sent. It expires in 5 minutes."})
    except Exception:
        if con: con.rollback()
        current_app.logger.exception("Phone OTP request failed")
        return fail("Unable to send verification code. Check the SMS provider and try again.",502)
    finally:
        if cur: cur.close()
        if con: con.close()

@features.route("/api/phone-otp/verify",methods=["POST"])
def verify_phone_otp():
    if not uid(): return fail("Please log in first.",401)
    data=request.get_json(silent=True) or {}; phone=str(data.get("phone","" )).strip(); otp=str(data.get("otp","" )).strip()
    if not phone.startswith("+") or not otp.isdigit() or len(otp)!=6: return fail("Enter the phone number and 6-digit code.")
    digest=hashlib.sha256((str(uid())+":"+otp+":"+os.getenv("FLASK_SECRET_KEY","")).encode()).hexdigest(); con=cur=None
    try:
        con=db(); cur=con.cursor(dictionary=True)
        cur.execute("SELECT id,otp_hash,attempts FROM phone_otps WHERE user_id=%s AND phone=%s AND expires_at>NOW() ORDER BY id DESC LIMIT 1",(uid(),phone)); row=cur.fetchone()
        if not row: return fail("Code expired or not found. Request a new code.",400)
        if row['attempts']>=5: return fail("Too many attempts. Request a new code.",429)
        if not secrets.compare_digest(row['otp_hash'],digest):
            cur.execute("UPDATE phone_otps SET attempts=attempts+1 WHERE id=%s",(row['id'],)); con.commit(); return fail("Incorrect verification code.",400)
        cur.execute("UPDATE users SET phone=%s,phone_verified=1 WHERE id=%s",(phone,uid())); cur.execute("DELETE FROM phone_otps WHERE user_id=%s",(uid(),)); con.commit()
        add_audit(uid(),"verify_phone")
        return jsonify({"message":"Phone number verified successfully."})
    except Exception: return fail("Unable to verify phone number.",500)
    finally:
        if cur: cur.close()
        if con: con.close()

@features.route("/export/finance.xlsx",methods=["GET"])
def export_finance_xlsx():
    if not uid(): return fail("Please log in first.",401)
    try:
        from openpyxl import Workbook
        con=db(); cur=con.cursor(dictionary=True)
        cur.execute("SELECT title,amount,category,expense_date AS entry_date,'Expense' AS kind FROM expenses WHERE user_id=%s UNION ALL SELECT title,amount,source AS category,income_date AS entry_date,'Income' AS kind FROM income WHERE user_id=%s ORDER BY entry_date DESC",(uid(),uid()))
        rows=cur.fetchall(); cur.close(); con.close()
        wb=Workbook(); ws=wb.active; ws.title="Transactions"; ws.append(["Type","Title","Amount","Category / Source","Date"])
        for row in rows: ws.append([row['kind'],row['title'],float(row['amount']),row['category'],row['entry_date'].isoformat() if hasattr(row['entry_date'],'isoformat') else str(row['entry_date'])])
        output=io.BytesIO(); wb.save(output); output.seek(0)
        return send_file(output,as_attachment=True,download_name="expense_manager_transactions.xlsx",mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    except Exception: current_app.logger.exception("Excel export failed"); return fail("Unable to export Excel file. Ensure migration 002 is applied.",500)

@features.route("/export/finance.pdf",methods=["GET"])
def export_finance_pdf():
    if not uid(): return fail("Please log in first.",401)
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
        con=db(); cur=con.cursor(dictionary=True)
        cur.execute("SELECT title,amount,category,expense_date AS entry_date,'Expense' AS kind FROM expenses WHERE user_id=%s UNION ALL SELECT title,amount,source AS category,income_date AS entry_date,'Income' AS kind FROM income WHERE user_id=%s ORDER BY entry_date DESC LIMIT 500",(uid(),uid()))
        rows=cur.fetchall(); cur.close(); con.close()
        output=io.BytesIO(); pdf=canvas.Canvas(output,pagesize=A4); width,height=A4; y=height-45
        pdf.setFont("Helvetica-Bold",16); pdf.drawString(40,y,"Expense Manager - Transactions"); y-=28
        pdf.setFont("Helvetica",9); pdf.drawString(40,y,"Type | Date | Title | Category / Source | Amount"); y-=18
        for row in rows:
            line=f"{row['kind']} | {row['entry_date']} | {str(row['title'])[:28]} | {str(row['category'])[:18]} | {row['amount']}"
            pdf.drawString(40,y,line[:115]); y-=14
            if y<45: pdf.showPage(); y=height-45; pdf.setFont("Helvetica",9)
        pdf.save(); output.seek(0)
        return send_file(output,as_attachment=True,download_name="expense_manager_transactions.pdf",mimetype="application/pdf")
    except Exception: current_app.logger.exception("PDF export failed"); return fail("Unable to export PDF file. Ensure migration 002 is applied.",500)

@features.route("/api/insights",methods=["GET"])
def insights():
    if not uid(): return fail("Please log in first.",401)
    con=cur=None
    try:
        con=db(); cur=con.cursor(dictionary=True)
        cur.execute("SELECT category,SUM(amount) total,COUNT(*) count FROM expenses WHERE user_id=%s AND expense_date>=DATE_SUB(CURDATE(),INTERVAL 30 DAY) GROUP BY category ORDER BY total DESC LIMIT 5",(uid(),))
        categories=cur.fetchall()
        for r in categories: r['total']=float(r['total'])
        cur.execute("SELECT COALESCE(SUM(amount),0) total FROM expenses WHERE user_id=%s AND expense_date>=DATE_SUB(CURDATE(),INTERVAL 30 DAY)",(uid(),)); spend=float(cur.fetchone()['total'])
        cur.execute("SELECT COALESCE(SUM(amount),0) total FROM income WHERE user_id=%s AND income_date>=DATE_SUB(CURDATE(),INTERVAL 30 DAY)",(uid(),)); inc=float(cur.fetchone()['total'])
        return jsonify({"period_days":30,"expense_total":spend,"income_total":inc,"net":inc-spend,"top_categories":categories,"note":"Insights are descriptive summaries of recorded transactions, not financial advice."})
    except Exception: return fail("Unable to calculate insights. Apply migration 002 first.",500)
    finally:
        if cur: cur.close()
        if con: con.close()
