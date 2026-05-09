# ZAV CODM CHECKER - Web Panel + Health Check Server
from flask import Flask, render_template, request, jsonify, redirect, url_for, session
from flask_cors import CORS
import os
import sqlite3
import hashlib
import secrets
from datetime import datetime, timedelta

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', secrets.token_hex(32))
CORS(app)

# ==================== AUTH DECORATOR ====================
def login_required(f):
    def wrapper(*args, **kwargs):
        if 'admin_id' not in session:
            return redirect(url_for('login_page'))
        return f(*args, **kwargs)
    wrapper.__name__ = f.__name__
    return wrapper

# ==================== PUBLIC ROUTES ====================
@app.route('/')
def login_page():
    return render_template('login.html')

@app.route('/health')
def health():
    return jsonify({
        "status": "ok",
        "service": "ZAV CODM Checker",
        "version": "2.0",
        "bot": "running"
    })

# ==================== AUTH ROUTES ====================
@app.route('/login', methods=['POST'])
def login():
    data = request.json
    username = data.get('username', '')
    password = data.get('password', '')
    
    # Simple authentication (palitan mo ito sa production!)
    if username == 'admin' and password == 'admin123':
        session['admin_id'] = 1
        session['admin_username'] = 'admin'
        session['admin_role'] = 'super_admin'
        return jsonify({"success": True, "redirect": "/dashboard"})
    
    return jsonify({"success": False, "error": "Invalid username or password"})

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login_page'))

# ==================== PANEL ROUTES ====================
@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html')

@app.route('/admin/keys')
@login_required
def admin_keys():
    return render_template('keys.html')

# ==================== API ROUTES ====================
@app.route('/api/stats')
@login_required
def api_stats():
    try:
        conn = sqlite3.connect('zav_codm.db')
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM license_keys")
        total_keys = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM license_keys WHERE is_active = 1")
        active_keys = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM check_history")
        total_checks = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM check_history WHERE codm_found = 1")
        codm_found = cursor.fetchone()[0]
        
        conn.close()
        
        return jsonify({
            "total_keys": total_keys,
            "active_keys": active_keys,
            "total_checks": total_checks,
            "codm_found": codm_found
        })
    except Exception as e:
        return jsonify({"error": str(e), "total_keys": 0, "active_keys": 0, "total_checks": 0, "codm_found": 0})

@app.route('/api/keys')
@login_required
def api_keys():
    try:
        conn = sqlite3.connect('zav_codm.db')
        cursor = conn.cursor()
        cursor.execute("SELECT key, type, max_checks, checks_used, created_by, created_at, expires_at, is_active FROM license_keys ORDER BY created_at DESC")
        results = cursor.fetchall()
        conn.close()
        
        return jsonify([{
            "key": r[0],
            "type": r[1],
            "max_checks": r[2],
            "checks_used": r[3],
            "created_by": r[4],
            "created_at": r[5],
            "expires_at": r[6],
            "is_active": bool(r[7])
        } for r in results])
    except Exception as e:
        return jsonify([])

@app.route('/api/generate-key', methods=['POST'])
@login_required
def api_generate_key():
    try:
        data = request.json
        key_type = data.get('type', 'basic')
        duration = int(data.get('duration', 30))
        max_checks = int(data.get('max_checks', 1000))
        
        prefix = "ZAV"
        if key_type == "premium":
            prefix = "ZAVP"
        elif key_type == "enterprise":
            prefix = "ZAVE"
        
        key = f"{prefix}-{secrets.token_hex(4).upper()}-{secrets.token_hex(4).upper()}"
        expires = (datetime.now() + timedelta(days=duration)).strftime("%Y-%m-%d %H:%M:%S")
        
        conn = sqlite3.connect('zav_codm.db')
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO license_keys (key, type, duration_days, max_checks, created_by, expires_at) VALUES (?, ?, ?, ?, ?, ?)",
            (key, key_type, duration, max_checks, session.get('admin_username', 'admin'), expires)
        )
        conn.commit()
        conn.close()
        
        return jsonify({"success": True, "key": key})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/deactivate-key', methods=['POST'])
@login_required
def api_deactivate_key():
    try:
        data = request.json
        key = data.get('key')
        
        conn = sqlite3.connect('zav_codm.db')
        cursor = conn.cursor()
        cursor.execute("UPDATE license_keys SET is_active = 0 WHERE key = ?", (key,))
        conn.commit()
        conn.close()
        
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/api/recent-checks')
@login_required
def api_recent_checks():
    try:
        conn = sqlite3.connect('zav_codm.db')
        cursor = conn.cursor()
        cursor.execute(
            "SELECT account, result, codm_found, is_clean, checked_at FROM check_history ORDER BY checked_at DESC LIMIT 50"
        )
        results = cursor.fetchall()
        conn.close()
        
        return jsonify([{
            "account": r[0],
            "result": r[1],
            "codm_found": bool(r[2]),
            "is_clean": bool(r[3]),
            "checked_at": r[4]
        } for r in results])
    except Exception as e:
        return jsonify([])

# ==================== ERROR HANDLERS ====================
@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404

@app.errorhandler(500)
def server_error(e):
    return jsonify({"error": "Server error"}), 500

# ==================== MAIN ====================
if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"🚀 ZAV CODM Panel running on port {port}")
    print(f"📊 Dashboard: http://localhost:{port}/dashboard")
    print(f"💚 Health: http://localhost:{port}/health")
    app.run(host="0.0.0.0", port=port, debug=False)