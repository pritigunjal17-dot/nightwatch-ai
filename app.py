
from flask import Flask, render_template, request, jsonify
import requests
import sqlite3
import threading
import socket
import ipaddress
from urllib.parse import urlparse
from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler

app = Flask(__name__)

DATABASE = "monitoring.db"

scheduler = BackgroundScheduler()
scheduler_lock = threading.Lock()

ALLOWED_INTERVALS = [1, 5, 10]


# Database connection
def get_db():
    conn = sqlite3.connect(DATABASE, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


# Validate public website URLs
def validate_url(url):
    try:
        parsed = urlparse(url)

        if parsed.scheme not in ("http", "https"):
            return False

        if not parsed.hostname or parsed.username or parsed.password:
            return False

        addresses = socket.getaddrinfo(
            parsed.hostname, None, type=socket.SOCK_STREAM
        )

        if not addresses:
            return False

        for address in addresses:
            ip = ipaddress.ip_address(address[4][0])
            if not ip.is_global:
                return False

        return True

    except (ValueError, socket.gaierror, OSError):
        return False


# Create database tables
def init_db():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS monitoring_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL,
            status TEXT NOT NULL,
            status_code INTEGER,
            response_time REAL,
            checked_at TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS monitored_websites (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            url TEXT NOT NULL UNIQUE,
            interval_minutes INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.commit()
    conn.close()


# Perform one website check and save the result
def perform_check(url):
    if not validate_url(url):
        status = "Offline"
        status_code = None
        response_time = None

    else:
        try:
            response = requests.get(
                url,
                timeout=10,
                allow_redirects=False
            )

            status = "Online" if response.ok else "Issue detected"
            status_code = response.status_code
            response_time = round(
                response.elapsed.total_seconds(), 3
            )

        except requests.RequestException:
            status = "Offline"
            status_code = None
            response_time = None

    checked_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    conn = get_db()

    conn.execute("""
        INSERT INTO monitoring_history
        (url, status, status_code, response_time, checked_at)
        VALUES (?, ?, ?, ?, ?)
    """, (url, status, status_code, response_time, checked_at))

    conn.commit()
    conn.close()

    return {
        "url": url,
        "status": status,
        "status_code": status_code,
        "response_time": response_time,
        "checked_at": checked_at
    }


# Scheduled website check
def scheduled_check(url):
    print(f"Automatic check started: {url}")
    result = perform_check(url)
    print(f"Automatic check completed: {result['status']}")


# Add a website to the scheduler
def schedule_monitor(monitor_id, url, interval):
    job_id = f"monitor_{monitor_id}"

    with scheduler_lock:
        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)

        scheduler.add_job(
            scheduled_check,
            trigger="interval",
            minutes=interval,
            args=[url],
            id=job_id,
            replace_existing=True,
            max_instances=1,
            coalesce=True
        )


# Restore scheduled websites after restarting the app
def restore_monitors():
    conn = get_db()

    monitors = conn.execute(
        "SELECT * FROM monitored_websites"
    ).fetchall()

    conn.close()

    for monitor in monitors:
        schedule_monitor(
            monitor["id"],
            monitor["url"],
            monitor["interval_minutes"]
        )


@app.route("/")
def home():
    return render_template("index.html")


# Manual website check
@app.route("/check", methods=["POST"])
def check_website():
    data = request.get_json(silent=True) or {}
    url = data.get("url", "").strip()

    if not url:
        return jsonify({"error": "Please enter a website URL"}), 400

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    if not validate_url(url):
        return jsonify({"error": "Please enter a valid public website URL"}), 400

    result = perform_check(url)
    return jsonify(result)


# Get monitoring history
@app.route("/history")
def get_history():
    conn = get_db()

    records = conn.execute("""
        SELECT * FROM monitoring_history
        ORDER BY id DESC
    """).fetchall()

    conn.close()

    return jsonify([dict(record) for record in records])


# Add a website for automatic monitoring
@app.route("/monitors", methods=["GET", "POST"])
def monitors():
    if request.method == "GET":
        conn = get_db()

        records = conn.execute("""
    SELECT
        m.*,
        (
            SELECT h.status
            FROM monitoring_history h
            WHERE h.url = m.url
            ORDER BY h.id DESC
            LIMIT 1
        ) AS last_status,
        (
            SELECT h.checked_at
            FROM monitoring_history h
            WHERE h.url = m.url
            ORDER BY h.id DESC
            LIMIT 1
        ) AS last_checked
    FROM monitored_websites m
    ORDER BY m.id DESC
""").fetchall()

        conn.close()
        return jsonify([dict(record) for record in records])

    data = request.get_json(silent=True) or {}

    url = data.get("url", "").strip()
    interval = data.get("interval", 1)

    if not url:
        return jsonify({"error": "Website URL is required"}), 400

    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    if not validate_url(url):
        return jsonify({"error": "Please enter a valid public website URL"}), 400

    try:
        interval = int(interval)
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid monitoring interval"}), 400

    if interval not in ALLOWED_INTERVALS:
        return jsonify({"error": "Choose 1, 5 or 10 minutes"}), 400

    conn = get_db()

    try:
        cursor = conn.execute("""
            INSERT INTO monitored_websites
            (url, interval_minutes, created_at)
            VALUES (?, ?, ?)
        """, (
            url,
            interval,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        monitor_id = cursor.lastrowid
        conn.commit()

    except sqlite3.IntegrityError:
        conn.close()
        return jsonify({"error": "This website is already being monitored"}), 409

    conn.close()

    schedule_monitor(monitor_id, url, interval)

    return jsonify({
        "message": "Automatic monitoring enabled",
        "id": monitor_id,
        "url": url,
        "interval": interval
    }), 201


# Remove a website from automatic monitoring
@app.route("/monitors/<int:monitor_id>", methods=["DELETE"])
def delete_monitor(monitor_id):
    conn = get_db()

    cursor = conn.execute(
        "DELETE FROM monitored_websites WHERE id = ?",
        (monitor_id,)
    )

    conn.commit()
    conn.close()

    if cursor.rowcount == 0:
        return jsonify({"error": "Monitor not found"}), 404

    job_id = f"monitor_{monitor_id}"

    with scheduler_lock:
        if scheduler.get_job(job_id):
            scheduler.remove_job(job_id)

    return jsonify({"message": "Automatic monitoring stopped"})


if __name__ == "__main__":
    init_db()

    scheduler.start()
    restore_monitors()

    print("NightWatch AI scheduler started.")

    app.run(debug=True, use_reloader=False)
