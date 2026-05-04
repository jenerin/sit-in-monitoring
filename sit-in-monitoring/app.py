from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
import json
import os
from datetime import datetime
from werkzeug.utils import secure_filename

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

app = Flask(__name__)
app.secret_key = "ccs_sitin_secret_key_2025"

DATA_DIR   = os.path.join(os.path.dirname(__file__), "data")
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "static", "images", "avatars")
os.makedirs(UPLOAD_DIR, exist_ok=True)

# ─── Helpers ────────────────────────────────────────────────────────────────

def load_json(filename):
    path = os.path.join(DATA_DIR, filename)
    if not os.path.exists(path):
        return []
    with open(path, "r") as f:
        return json.load(f)

def save_json(filename, data):
    path = os.path.join(DATA_DIR, filename)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)

def get_initials(name):
    parts = name.strip().split()
    if len(parts) >= 2:
        return (parts[0][0] + parts[-1][0]).upper()
    return name[:2].upper()

app.jinja_env.globals["get_initials"] = get_initials

# ─── Public Routes ───────────────────────────────────────────────────────────

@app.route("/")
def landing():
    students = load_json("students.json")
    # Sort students by reward_points descending for leaderboard
    sorted_students = sorted(students, key=lambda x: x.get("reward_points", 0), reverse=True)
    # Build unified leaderboard entries
    leaderboard = []
    for s in sorted_students[:10]:
        leaderboard.append({
            "student_id": s["id"],
            "student_name": s["name"],
            "course": s["course"],
            "reward_points": s.get("reward_points", 0),
            "total_sessions": s.get("sit_in_count", 0),
        })
    top3 = leaderboard[:3]
    rest = leaderboard[3:10]
    return render_template("landing.html", top3=top3, rest=rest)

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        student_id = request.form.get("student_id", "").strip()
        password = request.form.get("password", "").strip()

        # Admin check
        if student_id == "admin" and password == "admin123":
            session["user"] = {"id": "admin", "name": "Administrator", "role": "admin"}
            return redirect(url_for("admin_dashboard"))

        students = load_json("students.json")
        student = next((s for s in students if s["id"] == student_id and s["password"] == password), None)
        if student:
            session["user"] = {
                "id": student["id"],
                "name": student["name"],
                "course": student["course"],
                "year": student["year"],
                "role": "student"
            }
            return redirect(url_for("student_dashboard"))
        flash("Invalid credentials. Please try again.", "error")
    return render_template("login.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        students = load_json("students.json")
        student_id = request.form.get("student_id", "").strip()
        name = request.form.get("name", "").strip()
        course = request.form.get("course", "").strip()
        year = request.form.get("year", "1").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "").strip()
        confirm = request.form.get("confirm_password", "").strip()

        if password != confirm:
            flash("Passwords do not match.", "error")
            return render_template("register.html")
        if any(s["id"] == student_id for s in students):
            flash("Student ID already registered.", "error")
            return render_template("register.html")

        new_student = {
            "id": student_id,
            "name": name,
            "course": course,
            "year": int(year),
            "email": email,
            "password": password,
            "sessions_left": 30,
            "reward_points": 0,
            "sit_in_count": 0,
            "active_session": False,
            "current_lab": None,
            "current_subject": None,
            "login_time": None
        }
        students.append(new_student)
        save_json("students.json", students)
        flash("Registration successful! Please log in.", "success")
        return redirect(url_for("login"))
    return render_template("register.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("landing"))

# ─── Student Routes ──────────────────────────────────────────────────────────

def student_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session or session["user"].get("role") != "student":
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated


def add_notification(student_id, message):
    """Helper to add a notification for a student."""
    notif_path = os.path.join(DATA_DIR, "notifications.json")
    notifs = load_json("notifications.json") if os.path.exists(notif_path) else []
    notifs.append({
        "id": len(notifs) + 1,
        "student_id": student_id,
        "message": message,
        "date": datetime.now().strftime("%Y-%m-%d"),
        "read": False
    })
    save_json("notifications.json", notifs)


def get_unread_count(student_id):
    """Return count of unread notifications for a student."""
    notif_path = os.path.join(DATA_DIR, "notifications.json")
    notifs = load_json("notifications.json") if os.path.exists(notif_path) else []
    return sum(1 for n in notifs if n.get("student_id") == student_id and not n.get("read", False))

@app.route("/student/dashboard")
@student_required
def student_dashboard():
    students = load_json("students.json")
    student = next((s for s in students if s["id"] == session["user"]["id"]), None)
    announcements = load_json("announcements.json") if os.path.exists(os.path.join(DATA_DIR, "announcements.json")) else [
        {"title": "Welcome to CCS Lab Monitoring System", "body": "The new sit-in monitoring system is now live. Please register...", "date": "2025-01-18"},
        {"title": "Lab Schedule Update", "body": "Lab 3 will be under maintenance this Friday...", "date": "2025-01-12"}
    ]
    unread_count = get_unread_count(session["user"]["id"])
    # Find active session for this student
    sessions_data = load_json("sessions.json")
    active_session = next((s for s in sessions_data if s["student_id"] == session["user"]["id"] and s["status"] == "ACTIVE"), None)
    return render_template("student/dashboard.html", student=student, announcements=announcements[:5], unread_count=unread_count, active_session=active_session)

@app.route("/student/edit-profile", methods=["GET", "POST"])
@student_required
def student_edit_profile():
    students = load_json("students.json")
    student = next((s for s in students if s["id"] == session["user"]["id"]), None)
    if request.method == "POST":
        for s in students:
            if s["id"] == session["user"]["id"]:
                s["name"] = request.form.get("name", s["name"]).strip()
                s["course"] = request.form.get("course", s["course"]).strip()
                s["year"] = int(request.form.get("year", s["year"]))
                s["email"] = request.form.get("email", s.get("email", "")).strip()
                new_pass = request.form.get("new_password", "").strip()
                if new_pass:
                    s["password"] = new_pass
                # Handle photo upload
                photo = request.files.get("photo")
                if photo and photo.filename and allowed_file(photo.filename):
                    ext = photo.filename.rsplit('.', 1)[1].lower()
                    filename = secure_filename(f"{s['id']}.{ext}")
                    photo.save(os.path.join(UPLOAD_DIR, filename))
                    s["avatar"] = f"images/avatars/{filename}"
                student = s
                break
        save_json("students.json", students)
        session["user"]["name"] = student["name"]
        flash("Profile updated successfully.", "success")
        return redirect(url_for("student_edit_profile"))
    unread_count = get_unread_count(session["user"]["id"])
    return render_template("student/edit_profile.html", student=student, unread_count=unread_count)

@app.route("/student/history")
@student_required
def student_history():
    sessions_data = load_json("sessions.json")
    my_sessions = [s for s in sessions_data if s["student_id"] == session["user"]["id"]]
    unread_count = get_unread_count(session["user"]["id"])
    return render_template("student/history.html", sessions=my_sessions, unread_count=unread_count)

@app.route("/student/reservation", methods=["GET", "POST"])
@student_required
def student_reservation():
    reservations = load_json("reservations.json")
    my_reservations = [r for r in reservations if r["student_id"] == session["user"]["id"]]

    # Load admin-set PC status so the student map reflects real availability
    pc_status_path = os.path.join(DATA_DIR, "pc_status.json")
    pc_status = load_json("pc_status.json") if os.path.exists(pc_status_path) else {}
    labs = ["Lab 1", "Lab 2", "Lab 3"]
    for lab in labs:
        if lab not in pc_status:
            pc_status[lab] = {}
        for i in range(1, 31):
            if str(i) not in pc_status[lab]:
                pc_status[lab][str(i)] = "available"

    if request.method == "POST":
        pc_number = request.form.get("pc_number", "").strip()
        if not pc_number:
            flash("Please select a PC from the map.", "error")
            return render_template("student/reservation.html",
                                   reservations=my_reservations,
                                   all_reservations=reservations,
                                   pc_status=pc_status)
        new_res = {
            "id": len(reservations) + 1,
            "student_id": session["user"]["id"],
            "student_name": session["user"]["name"],
            "lab": request.form.get("lab"),
            "pc_number": int(pc_number),
            "date": request.form.get("date"),
            "time_slot": request.form.get("time_slot"),
            "subject": request.form.get("subject"),
            "status": "PENDING"
        }
        reservations.append(new_res)
        save_json("reservations.json", reservations)
        flash("Reservation submitted successfully.", "success")
        return redirect(url_for("student_reservation"))
    unread_count = get_unread_count(session["user"]["id"])
    return render_template("student/reservation.html",
                           reservations=my_reservations,
                           all_reservations=reservations,
                           pc_status=pc_status,
                           unread_count=unread_count)

@app.route("/student/announcements")
@student_required
def student_announcements():
    announcements = load_json("announcements.json") if os.path.exists(os.path.join(DATA_DIR, "announcements.json")) else [
        {"title": "Welcome to CCS Lab Monitoring System", "body": "The new sit-in monitoring system is now live. Please register and explore the features.", "date": "2025-01-18"},
        {"title": "Lab Schedule Update", "body": "Lab 3 will be under maintenance this Friday. Please use Lab 1 or Lab 2.", "date": "2025-01-12"}
    ]
    unread_count = get_unread_count(session["user"]["id"])
    return render_template("student/announcements.html", announcements=announcements, unread_count=unread_count)

@app.route("/student/rewards")
@student_required
def student_rewards():
    students = load_json("students.json")
    student = next((s for s in students if s["id"] == session["user"]["id"]), None)
    # Show ALL students sorted by points (up to 10), so leaderboard is never empty
    leaderboard = sorted(students, key=lambda x: x.get("reward_points", 0), reverse=True)[:10]
    unread_count = get_unread_count(session["user"]["id"])
    return render_template("student/rewards.html", student=student, leaderboard=leaderboard, unread_count=unread_count)

@app.route("/student/notifications")
@student_required
def student_notifications():
    notif_path = os.path.join(DATA_DIR, "notifications.json")
    all_notifs = load_json("notifications.json") if os.path.exists(notif_path) else []
    my_notifs = [n for n in all_notifs if n.get("student_id") == session["user"]["id"]]
    # Mark all as read
    changed = False
    for n in all_notifs:
        if n.get("student_id") == session["user"]["id"] and not n.get("read", False):
            n["read"] = True
            changed = True
    if changed:
        save_json("notifications.json", all_notifs)
    return render_template("student/notifications.html", notifications=my_notifs)


@app.route("/student/rules")
@student_required
def student_rules():
    unread_count = get_unread_count(session["user"]["id"])
    return render_template("student/rules.html", unread_count=unread_count)

@app.route("/student/sessions")
@student_required
def student_sessions():
    sessions_data = load_json("sessions.json")
    my_sessions = [s for s in sessions_data if s["student_id"] == session["user"]["id"]]
    unread_count = get_unread_count(session["user"]["id"])
    return render_template("student/sessions.html", sessions=my_sessions, unread_count=unread_count)

@app.route("/student/end-session/<int:session_id>")
@student_required
def student_end_session(session_id):
    sessions_data = load_json("sessions.json")
    students = load_json("students.json")
    for s in sessions_data:
        if s["id"] == session_id and s["student_id"] == session["user"]["id"]:
            s["status"] = "DONE"
            s["time_out"] = datetime.now().strftime("%H:%M")
            for st in students:
                if st["id"] == session["user"]["id"]:
                    st["active_session"] = False
                    st["current_lab"] = None
                    st["current_subject"] = None
                    st["login_time"] = None
                    st["reward_points"] = st.get("reward_points", 0) + 10
                    break
            break
    save_json("sessions.json", sessions_data)
    save_json("students.json", students)
    add_notification(session["user"]["id"], "Your sit-in session has been marked as done. You earned 10 reward points!")
    flash("Session marked as done. You earned 10 reward points!", "success")
    return redirect(url_for("student_history"))

# ─── Admin Routes ────────────────────────────────────────────────────────────

def admin_required(f):
    from functools import wraps
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user" not in session or session["user"].get("role") != "admin":
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated

@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    students = load_json("students.json")
    sessions_data = load_json("sessions.json")
    reservations = load_json("reservations.json")
    active_sitin = [s for s in sessions_data if s["status"] == "ACTIVE"]
    recent = sorted(sessions_data, key=lambda x: x["id"], reverse=True)[:5]
    pending_reservations = [r for r in reservations if r["status"] == "PENDING"]
    stats = {
        "total_students": len(students),
        "active_sitins": len(active_sitin),
        "total_sitins": len(sessions_data),
        "reservations": len(reservations),
        "pending_reservations": len(pending_reservations)
    }
    return render_template("admin/dashboard.html", stats=stats, recent_sitins=recent, pending_reservations=pending_reservations)

@app.route("/admin/search-student", methods=["GET", "POST"])
@admin_required
def admin_search_student():
    result = None
    query = ""
    if request.method == "POST":
        query = request.form.get("query", "").strip().lower()
        students = load_json("students.json")
        result = [s for s in students if query in s["name"].lower() or query in s["id"].lower()]
    return render_template("admin/search_student.html", result=result, query=query)

@app.route("/admin/student-list")
@admin_required
def admin_student_list():
    students = load_json("students.json")
    return render_template("admin/student_list.html", students=students)

@app.route("/admin/student/delete/<student_id>", methods=["POST"])
@admin_required
def admin_delete_student(student_id):
    students = load_json("students.json")
    students = [s for s in students if s["id"] != student_id]
    save_json("students.json", students)
    flash(f"Student {student_id} has been deleted.", "success")
    return redirect(url_for("admin_student_list"))


@app.route("/admin/student/view/<student_id>")
@admin_required
def admin_view_student(student_id):
    students = load_json("students.json")
    student = next((s for s in students if s["id"] == student_id), None)
    if not student:
        flash("Student not found.", "error")
        return redirect(url_for("admin_student_list"))
    sessions_data = load_json("sessions.json")
    student_sessions = [s for s in sessions_data if s["student_id"] == student_id]
    return render_template("admin/student_list.html", students=students,
                           view_student=student, student_sessions=student_sessions)

@app.route("/admin/log-sitin", methods=["GET", "POST"])
@admin_required
def admin_log_sitin():
    students = load_json("students.json")
    if request.method == "POST":
        sessions_data = load_json("sessions.json")
        student_id = request.form.get("student_id")
        student = next((s for s in students if s["id"] == student_id), None)
        if student:
            new_session = {
                "id": len(sessions_data) + 1,
                "student_id": student_id,
                "student_name": student["name"],
                "lab": request.form.get("lab"),
                "subject": request.form.get("subject"),
                "date": datetime.now().strftime("%Y-%m-%d"),
                "time_in": datetime.now().strftime("%H:%M"),
                "time_out": None,
                "status": "ACTIVE"
            }
            sessions_data.append(new_session)
            save_json("sessions.json", sessions_data)
            for s in students:
                if s["id"] == student_id:
                    s["active_session"] = True
                    s["current_lab"] = new_session["lab"]
                    s["current_subject"] = new_session["subject"]
                    s["login_time"] = new_session["time_in"]
                    s["sit_in_count"] = s.get("sit_in_count", 0) + 1
                    if s["sessions_left"] > 0:
                        s["sessions_left"] -= 1
                    break
            save_json("students.json", students)
            flash(f"Sit-in logged for {student['name']}.", "success")
        else:
            flash("Student not found.", "error")
        return redirect(url_for("admin_log_sitin"))
    return render_template("admin/log_sitin.html", students=students)

@app.route("/admin/current-sitins")
@admin_required
def admin_current_sitins():
    sessions_data = load_json("sessions.json")
    active = [s for s in sessions_data if s["status"] == "ACTIVE"]
    return render_template("admin/current_sitin.html", sessions=active)

@app.route("/admin/end-sitin/<int:session_id>")
@admin_required
def admin_end_sitin(session_id):
    sessions_data = load_json("sessions.json")
    students = load_json("students.json")
    ended_student_id = None
    for s in sessions_data:
        if s["id"] == session_id:
            s["status"] = "DONE"
            s["time_out"] = datetime.now().strftime("%H:%M")
            ended_student_id = s["student_id"]
            for st in students:
                if st["id"] == s["student_id"]:
                    st["active_session"] = False
                    st["current_lab"] = None
                    st["current_subject"] = None
                    st["login_time"] = None
                    st["reward_points"] = st.get("reward_points", 0) + 10
                    break
            break
    save_json("sessions.json", sessions_data)
    save_json("students.json", students)
    if ended_student_id:
        add_notification(ended_student_id, "Your sit-in session has been ended by the admin. You earned 10 reward points!")
    flash("Sit-in ended successfully.", "success")
    return redirect(url_for("admin_current_sitins"))

@app.route("/admin/records")
@admin_required
def admin_records():
    sessions_data = load_json("sessions.json")
    return render_template("admin/records.html", sessions=sessions_data)


@app.route("/admin/records/download")
@admin_required
def admin_records_download():
    from flask import Response
    import csv
    import io
    sessions_data = load_json("sessions.json")
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["#", "Student Name", "Student ID", "Lab", "Subject", "Date", "Time In", "Time Out", "Status"])
    for i, s in enumerate(sessions_data, 1):
        writer.writerow([
            i,
            s.get("student_name", ""),
            s.get("student_id", ""),
            s.get("lab", ""),
            s.get("subject", ""),
            s.get("date", ""),
            s.get("time_in", ""),
            s.get("time_out", "") or "",
            s.get("status", "")
        ])
    output.seek(0)
    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={"Content-Disposition": "attachment; filename=sitin_records.csv"}
    )

@app.route("/admin/reservation")
@admin_required
def admin_reservation():
    reservations = load_json("reservations.json")
    pc_status_path = os.path.join(DATA_DIR, "pc_status.json")
    pc_status = load_json("pc_status.json") if os.path.exists(pc_status_path) else {}
    labs = ["Lab 1", "Lab 2", "Lab 3"]
    # Ensure all labs have 30 PCs
    for lab in labs:
        if lab not in pc_status:
            pc_status[lab] = {}
        for i in range(1, 31):
            if str(i) not in pc_status[lab]:
                pc_status[lab][str(i)] = "available"
    return render_template("admin/admin_reservation.html", reservations=reservations, pc_status=pc_status, labs=labs)

@app.route("/admin/reservation/approve/<int:res_id>")
@admin_required
def admin_approve_reservation(res_id):
    reservations = load_json("reservations.json")
    approved_student_id = None
    approved_lab = None
    approved_pc = None
    approved_subject = None
    approved_date = None
    approved_student_name = None
    for r in reservations:
        if r["id"] == res_id:
            r["status"] = "APPROVED"
            approved_student_id = r["student_id"]
            approved_lab = r["lab"]
            approved_pc = r["pc_number"]
            approved_subject = r.get("subject", "")
            approved_date = r.get("date", datetime.now().strftime("%Y-%m-%d"))
            approved_student_name = r.get("student_name", "")
            break
    save_json("reservations.json", reservations)

    if approved_student_id:
        # Create a sit-in session for the approved reservation
        sessions_data = load_json("sessions.json")
        students = load_json("students.json")
        new_session = {
            "id": len(sessions_data) + 1,
            "student_id": approved_student_id,
            "student_name": approved_student_name,
            "lab": approved_lab,
            "subject": approved_subject,
            "date": approved_date,
            "time_in": datetime.now().strftime("%H:%M"),
            "time_out": None,
            "status": "ACTIVE",
            "pc_number": approved_pc
        }
        sessions_data.append(new_session)
        save_json("sessions.json", sessions_data)

        # Update student active session flags
        for st in students:
            if st["id"] == approved_student_id:
                st["active_session"] = True
                st["current_lab"] = approved_lab
                st["current_subject"] = approved_subject
                st["login_time"] = new_session["time_in"]
                st["sit_in_count"] = st.get("sit_in_count", 0) + 1
                if st.get("sessions_left", 0) > 0:
                    st["sessions_left"] -= 1
                break
        save_json("students.json", students)

        add_notification(approved_student_id,
            f"Your reservation for {approved_lab} — PC {approved_pc} has been approved. Your sit-in session has started!")
    flash("Reservation approved and sit-in session started.", "success")
    return redirect(url_for("admin_reservation"))


@app.route("/admin/reservation/reject/<int:res_id>")
@admin_required
def admin_reject_reservation(res_id):
    reservations = load_json("reservations.json")
    rejected_student_id = None
    rejected_lab = None
    rejected_pc = None
    for r in reservations:
        if r["id"] == res_id:
            r["status"] = "REJECTED"
            rejected_student_id = r["student_id"]
            rejected_lab = r["lab"]
            rejected_pc = r["pc_number"]
            break
    save_json("reservations.json", reservations)
    if rejected_student_id:
        add_notification(rejected_student_id,
            f"Your reservation for {rejected_lab} — PC {rejected_pc} has been rejected by the admin.")
    flash("Reservation rejected.", "success")
    return redirect(url_for("admin_reservation"))


@app.route("/admin/reservation/pc-status", methods=["POST"])
@admin_required
def admin_update_pc_status():
    lab = request.form.get("lab")
    pc = request.form.get("pc")
    status = request.form.get("status")
    valid_statuses = ["available", "unavailable", "under_maintenance", "reserved"]
    if lab and pc and status in valid_statuses:
        pc_data = load_json("pc_status.json") if os.path.exists(os.path.join(DATA_DIR, "pc_status.json")) else {}
        if lab not in pc_data:
            pc_data[lab] = {}
        pc_data[lab][str(pc)] = status
        save_json("pc_status.json", pc_data)
        return jsonify({"success": True})
    return jsonify({"success": False, "error": "Invalid data"}), 400

@app.route("/admin/rewards")
@admin_required
def admin_rewards():
    students = load_json("students.json")
    leaderboard = sorted(students, key=lambda x: x.get("reward_points", 0), reverse=True)
    return render_template("admin/rewards.html", leaderboard=leaderboard)

@app.route("/admin/rewards/give-points", methods=["POST"])
@admin_required
def admin_give_points():
    student_id = request.form.get("student_id", "").strip()
    try:
        points = int(request.form.get("points", 0))
    except ValueError:
        points = 0
    reason = request.form.get("reason", "Manual award").strip() or "Manual award"

    if not student_id or points <= 0:
        flash("Invalid student or points value.", "error")
        return redirect(url_for("admin_rewards"))

    students = load_json("students.json")
    target = None
    for s in students:
        if s["id"] == student_id:
            s["reward_points"] = s.get("reward_points", 0) + points
            target = s
            break

    if target:
        save_json("students.json", students)
        flash(f"✔ Added {points} pts to {target['name']} — {reason}.", "success")
    else:
        flash("Student not found.", "error")

    return redirect(url_for("admin_rewards"))

@app.route("/admin/announcements", methods=["GET", "POST"])
@admin_required
def admin_announcements():
    ann_path = os.path.join(DATA_DIR, "announcements.json")
    announcements = load_json("announcements.json") if os.path.exists(ann_path) else []
    if request.method == "POST":
        new_ann = {
            "id": len(announcements) + 1,
            "title": request.form.get("title", "").strip(),
            "body": request.form.get("body", "").strip(),
            "date": datetime.now().strftime("%Y-%m-%d")
        }
        announcements.insert(0, new_ann)
        save_json("announcements.json", announcements)
        # Notify all students about the new announcement
        students = load_json("students.json")
        for st in students:
            add_notification(st["id"],
                f"📢 New Announcement: {new_ann['title']} — {new_ann['body'][:80]}{'...' if len(new_ann['body']) > 80 else ''}")
        flash("Announcement posted.", "success")
        return redirect(url_for("admin_announcements"))
    return render_template("admin/announcements.html", announcements=announcements)

@app.route("/admin/analytics")
@admin_required
def admin_analytics():
    students = load_json("students.json")
    sessions_data = load_json("sessions.json")
    return render_template("admin/analytics.html", students=students, sessions=sessions_data)

@app.route("/admin/reports")
@admin_required
def admin_reports():
    sessions_data = load_json("sessions.json")
    return render_template("admin/reports.html", sessions=sessions_data)

@app.route("/admin/reports/pdf")
@admin_required
def admin_reports_pdf():
    """Generate a printable HTML page that auto-triggers the browser print dialog (Save as PDF)."""
    sessions_data = load_json("sessions.json")
    students = load_json("students.json")
    return render_template("admin/reports_pdf.html",
                           sessions=sessions_data,
                           students=students,
                           generated=datetime.now().strftime("%Y-%m-%d %H:%M"))

# ─── Run ─────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app.run(debug=True, port=5000)
