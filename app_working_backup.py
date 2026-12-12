from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "lifelink_secret_key"


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_db_connection():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="lifelink@2324",
        database="lifelink"
    )


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():
    return render_template("index.html")


# =========================================================
# USER REGISTRATION
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        password = request.form["password"]
        blood_group = request.form.get("blood_group")
        city = request.form.get("city")

        hashed_password = generate_password_hash(password)

        db = get_db_connection()
        cursor = db.cursor()

        try:

            cursor.execute("""
                INSERT INTO users
                (name, email, phone, password, role, blood_group, city)
                VALUES (%s, %s, %s, %s, 'donor', %s, %s)
            """, (
                name,
                email,
                phone,
                hashed_password,
                blood_group,
                city
            ))

            db.commit()

            flash("Registration successful! Please login.", "success")

            return redirect(url_for("login"))

        except mysql.connector.Error as e:

            db.rollback()

            flash("Registration failed. Email may already exist.", "danger")

            print("Registration Error:", e)

        finally:

            cursor.close()
            db.close()

    return render_template("register.html")


# =========================================================
# USER LOGIN
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute(
            "SELECT * FROM users WHERE email = %s",
            (email,)
        )

        user = cursor.fetchone()

        cursor.close()
        db.close()

        if user and check_password_hash(user["password"], password):

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["role"] = user["role"]

            if user["role"] == "donor":
                return redirect(url_for("donor_dashboard"))

            return redirect(url_for("dashboard"))

        flash("Invalid email or password.", "danger")

    return render_template("login.html")


# =========================================================
# USER DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    return render_template(
        "index.html"
    )


# =========================================================
# DONOR DASHBOARD
# =========================================================

@app.route("/donor-dashboard")
def donor_dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    donor_id = session["user_id"]

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Donor details
    cursor.execute("""
        SELECT *
        FROM users
        WHERE id = %s
    """, (donor_id,))

    donor = cursor.fetchone()

    # Donor requests
    cursor.execute("""
        SELECT
            dr.id AS response_id,
            dr.response,
            dr.created_at,

            br.id AS request_id,
            br.patient_name,
            br.blood_group,
            br.units_required,
            br.urgency,
            br.city,
            br.contact_phone,
            br.status,
            br.created_at AS request_created_at

        FROM donor_responses dr

        JOIN blood_requests br
        ON dr.request_id = br.id

        WHERE dr.donor_id = %s

        ORDER BY
            CASE
                WHEN br.urgency = 'critical' THEN 1
                WHEN br.urgency = 'urgent' THEN 2
                ELSE 3
            END,
            br.created_at DESC
    """, (donor_id,))

    requests = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "donor_dashboard.html",
        donor=donor,
        requests=requests
    )


# =========================================================
# TOGGLE DONOR AVAILABILITY
# =========================================================

@app.route("/toggle-availability", methods=["POST"])
def toggle_availability():

    if "user_id" not in session:
        return redirect(url_for("login"))

    donor_id = session["user_id"]

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT is_available
        FROM users
        WHERE id = %s
    """, (donor_id,))

    donor = cursor.fetchone()

    new_status = not bool(donor["is_available"])

    cursor.execute("""
        UPDATE users
        SET is_available = %s
        WHERE id = %s
    """, (
        new_status,
        donor_id
    ))

    db.commit()

    cursor.close()
    db.close()

    return redirect(url_for("donor_dashboard"))


# =========================================================
# DONOR ACCEPT / DECLINE REQUEST
# =========================================================

@app.route("/respond-request/<int:response_id>/<action>", methods=["POST"])
def respond_request(response_id, action):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if action not in ["accepted", "declined"]:
        return redirect(url_for("donor_dashboard"))

    donor_id = session["user_id"]

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT *
        FROM donor_responses
        WHERE id = %s
        AND donor_id = %s
    """, (
        response_id,
        donor_id
    ))

    response = cursor.fetchone()

    if not response:
        cursor.close()
        db.close()
        return redirect(url_for("donor_dashboard"))

    cursor.execute("""
        UPDATE donor_responses
        SET response = %s,
            responded_at = NOW()
        WHERE id = %s
    """, (
        action,
        response_id
    ))

    # If donor accepts, request becomes matched
    if action == "accepted":

        cursor.execute("""
            UPDATE blood_requests
            SET status = 'matched'
            WHERE id = %s
            AND status = 'pending'
        """, (response["request_id"],))

    db.commit()

    cursor.close()
    db.close()

    return redirect(url_for("donor_dashboard"))


# =========================================================
# FIND BLOOD
# =========================================================

@app.route("/find-blood", methods=["GET", "POST"])
def find_blood():

    donors = []

    if request.method == "POST":

        blood_group = request.form.get("blood_group")
        city = request.form.get("city")

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute("""
            SELECT
                id,
                name,
                phone,
                blood_group,
                city
            FROM users
            WHERE role = 'donor'
            AND blood_group = %s
            AND city = %s
            AND is_available = TRUE
        """, (
            blood_group,
            city
        ))

        donors = cursor.fetchall()

        cursor.close()
        db.close()

    return render_template(
        "find_blood.html",
        donors=donors
    )


# =========================================================
# REQUEST BLOOD
# =========================================================

@app.route("/request-blood", methods=["GET", "POST"])
def request_blood():

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Get hospitals
    cursor.execute("""
        SELECT *
        FROM hospitals
        WHERE is_verified = TRUE
        ORDER BY name
    """)

    hospitals = cursor.fetchall()

    cursor.close()
    db.close()

    if request.method == "POST":

        if "user_id" not in session:
            return redirect(url_for("login"))

        requester_id = session["user_id"]

        patient_name = request.form["patient_name"]
        blood_group = request.form["blood_group"]
        units_required = request.form["units_required"]
        hospital_id = request.form.get("hospital_id")
        city = request.form["city"]
        urgency = request.form["urgency"]
        contact_phone = request.form["contact_phone"]

        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute("""
            INSERT INTO blood_requests
            (
                requester_id,
                hospital_id,
                blood_group,
                units_required,
                urgency,
                patient_name,
                contact_phone,
                city
            )
            VALUES
            (%s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            requester_id,
            hospital_id if hospital_id else None,
            blood_group,
            units_required,
            urgency,
            patient_name,
            contact_phone,
            city
        ))

        request_id = cursor.lastrowid

        # Find matching available donors
        cursor.execute("""
            SELECT id
            FROM users
            WHERE role = 'donor'
            AND blood_group = %s
            AND city = %s
            AND is_available = TRUE
        """, (
            blood_group,
            city
        ))

        donors = cursor.fetchall()

        for donor in donors:

            cursor.execute("""
                INSERT INTO donor_responses
                (
                    request_id,
                    donor_id,
                    response
                )
                VALUES
                (%s, %s, 'pending')
            """, (
                request_id,
                donor[0]
            ))

        db.commit()

        cursor.close()
        db.close()

        return redirect(
            url_for(
                "request_status",
                request_id=request_id
            )
        )

    return render_template(
        "request_blood.html",
        hospitals=hospitals
    )


# =========================================================
# REQUEST STATUS
# =========================================================

@app.route("/request-status/<int:request_id>")
def request_status(request_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            br.*,
            h.name AS hospital_name
        FROM blood_requests br
        LEFT JOIN hospitals h
        ON br.hospital_id = h.id
        WHERE br.id = %s
        AND br.requester_id = %s
    """, (
        request_id,
        session["user_id"]
    ))

    blood_request = cursor.fetchone()

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM donor_responses
        WHERE request_id = %s
    """, (request_id,))

    total = cursor.fetchone()["total"]

    cursor.execute("""
        SELECT COUNT(*) AS accepted
        FROM donor_responses
        WHERE request_id = %s
        AND response = 'accepted'
    """, (request_id,))

    accepted = cursor.fetchone()["accepted"]

    cursor.execute("""
        SELECT COUNT(*) AS pending
        FROM donor_responses
        WHERE request_id = %s
        AND response = 'pending'
    """, (request_id,))

    pending = cursor.fetchone()["pending"]

    cursor.execute("""
        SELECT COUNT(*) AS declined
        FROM donor_responses
        WHERE request_id = %s
        AND response = 'declined'
    """, (request_id,))

    declined = cursor.fetchone()["declined"]

    cursor.close()
    db.close()

    return render_template(
        "request_status.html",
        blood_request=blood_request,
        total=total,
        accepted=accepted,
        pending=pending,
        declined=declined
    )


# =========================================================
# MY REQUESTS
# =========================================================

@app.route("/my-requests")
def my_requests():

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    cursor.execute("""
        SELECT
            br.*,
            h.name AS hospital_name
        FROM blood_requests br
        LEFT JOIN hospitals h
        ON br.hospital_id = h.id
        WHERE br.requester_id = %s
        ORDER BY br.created_at DESC
    """, (
        session["user_id"],
    ))

    requests = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "my_requests.html",
        requests=requests
    )


# =========================================================
# HOSPITAL REGISTRATION
# =========================================================

@app.route("/hospital-register", methods=["GET", "POST"])
def hospital_register():

    if request.method == "POST":

        name = request.form["name"]
        email = request.form["email"]
        phone = request.form["phone"]
        password = request.form["password"]
        address = request.form["address"]
        city = request.form["city"]

        hashed_password = generate_password_hash(password)

        db = get_db_connection()
        cursor = db.cursor()

        try:

            cursor.execute("""
                INSERT INTO hospitals
                (
                    name,
                    email,
                    password,
                    phone,
                    address,
                    city,
                    is_verified
                )
                VALUES
                (%s, %s, %s, %s, %s, %s, FALSE)
            """, (
                name,
                email,
                hashed_password,
                phone,
                address,
                city
            ))

            db.commit()

            flash(
                "Hospital registration successful. Verification is pending.",
                "success"
            )

            return redirect(url_for("hospital_login"))

        except mysql.connector.Error as e:

            db.rollback()

            print("Hospital Registration Error:", e)

            flash(
                "Hospital registration failed. Email may already exist.",
                "danger"
            )

        finally:

            cursor.close()
            db.close()

    return render_template("hospital_register.html")


# =========================================================
# HOSPITAL LOGIN
# =========================================================

@app.route("/hospital-login", methods=["GET", "POST"])
def hospital_login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM hospitals
            WHERE email = %s
        """, (email,))

        hospital = cursor.fetchone()

        cursor.close()
        db.close()

        if hospital and check_password_hash(
            hospital["password"],
            password
        ):

            session["hospital_id"] = hospital["id"]
            session["hospital_name"] = hospital["name"]

            return redirect(
                url_for("hospital_dashboard")
            )

        flash(
            "Invalid hospital email or password.",
            "danger"
        )

    return render_template("hospital_login.html")


# =========================================================
# HOSPITAL DASHBOARD
# =========================================================

@app.route("/hospital-dashboard")
def hospital_dashboard():

    if "hospital_id" not in session:
        return redirect(url_for("hospital_login"))

    hospital_id = session["hospital_id"]

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Hospital information
    cursor.execute("""
        SELECT *
        FROM hospitals
        WHERE id = %s
    """, (hospital_id,))

    hospital = cursor.fetchone()

    # All requests for hospital
    cursor.execute("""
        SELECT
            br.*,
            u.name AS requester_name
        FROM blood_requests br
        LEFT JOIN users u
        ON br.requester_id = u.id
        WHERE br.hospital_id = %s
        ORDER BY
            CASE
                WHEN br.urgency = 'critical' THEN 1
                WHEN br.urgency = 'urgent' THEN 2
                ELSE 3
            END,
            br.created_at DESC
    """, (hospital_id,))

    requests = cursor.fetchall()

    # Total
    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM blood_requests
        WHERE hospital_id = %s
    """, (hospital_id,))

    total_requests = cursor.fetchone()["count"]

    # Pending
    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM blood_requests
        WHERE hospital_id = %s
        AND status = 'pending'
    """, (hospital_id,))

    pending_requests = cursor.fetchone()["count"]

    # Matched
    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM blood_requests
        WHERE hospital_id = %s
        AND status = 'matched'
    """, (hospital_id,))

    matched_requests = cursor.fetchone()["count"]

    # Fulfilled
    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM blood_requests
        WHERE hospital_id = %s
        AND status = 'fulfilled'
    """, (hospital_id,))

    fulfilled_requests = cursor.fetchone()["count"]

    # Cancelled
    cursor.execute("""
        SELECT COUNT(*) AS count
        FROM blood_requests
        WHERE hospital_id = %s
        AND status = 'cancelled'
    """, (hospital_id,))

    cancelled_requests = cursor.fetchone()["count"]

    cursor.close()
    db.close()

    return render_template(
        "hospital_dashboard.html",
        hospital=hospital,
        requests=requests,
        total_requests=total_requests,
        pending_requests=pending_requests,
        matched_requests=matched_requests,
        fulfilled_requests=fulfilled_requests,
        cancelled_requests=cancelled_requests
    )


# =========================================================
# HOSPITAL APPROVE REQUEST
# =========================================================

@app.route(
    "/hospital/request/<int:request_id>/approve",
    methods=["POST"]
)
def hospital_approve_request(request_id):

    if "hospital_id" not in session:
        return redirect(url_for("hospital_login"))

    hospital_id = session["hospital_id"]

    db = get_db_connection()
    cursor = db.cursor()

    cursor.execute("""
        UPDATE blood_requests
        SET status = 'matched'
        WHERE id = %s
        AND hospital_id = %s
        AND status = 'pending'
    """, (
        request_id,
        hospital_id
    ))

    db.commit()

    cursor.close()
    db.close()

    return redirect(
        url_for("hospital_dashboard")
    )


# =========================================================
# HOSPITAL REJECT / CANCEL REQUEST
# =========================================================

@app.route(
    "/hospital/request/<int:request_id>/reject",
    methods=["POST"]
)
def hospital_reject_request(request_id):

    if "hospital_id" not in session:
        return redirect(url_for("hospital_login"))

    hospital_id = session["hospital_id"]

    db = get_db_connection()
    cursor = db.cursor()

    cursor.execute("""
        UPDATE blood_requests
        SET status = 'cancelled'
        WHERE id = %s
        AND hospital_id = %s
        AND status IN ('pending', 'matched')
    """, (
        request_id,
        hospital_id
    ))

    db.commit()

    cursor.close()
    db.close()

    return redirect(
        url_for("hospital_dashboard")
    )


# =========================================================
# HOSPITAL MARK REQUEST FULFILLED
# =========================================================

@app.route(
    "/hospital/request/<int:request_id>/fulfilled",
    methods=["POST"]
)
def hospital_fulfill_request(request_id):

    if "hospital_id" not in session:
        return redirect(url_for("hospital_login"))

    hospital_id = session["hospital_id"]

    db = get_db_connection()
    cursor = db.cursor()

    cursor.execute("""
        UPDATE blood_requests
        SET status = 'fulfilled'
        WHERE id = %s
        AND hospital_id = %s
        AND status = 'matched'
    """, (
        request_id,
        hospital_id
    ))

    db.commit()

    cursor.close()
    db.close()

    return redirect(
        url_for("hospital_dashboard")
    )


# =========================================================
# HOSPITAL LOGOUT
# =========================================================

@app.route("/hospital-logout")
def hospital_logout():

    session.pop("hospital_id", None)
    session.pop("hospital_name", None)

    return redirect(
        url_for("hospital_login")
    )


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(
        url_for("home")
    )


# =========================================================
# ADMIN LOGIN
# =========================================================

@app.route("/admin-login", methods=["GET", "POST"])
def admin_login():

    if request.method == "POST":

        email = request.form["email"]
        password = request.form["password"]

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        cursor.execute("""
            SELECT *
            FROM users
            WHERE email = %s
            AND role = 'admin'
        """, (email,))

        admin = cursor.fetchone()

        cursor.close()
        db.close()

        if admin and check_password_hash(admin["password"], password):

            session["admin_id"] = admin["id"]
            session["admin_name"] = admin["name"]

            return redirect(
                url_for("admin_dashboard")
            )

        return "Invalid Admin Email or Password"

    return render_template("admin_login.html")


# =========================================================
# ADMIN VERIFY HOSPITAL
# =========================================================

@app.route("/admin/hospital/<int:hospital_id>/verify", methods=["POST"])
def admin_verify_hospital(hospital_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    db = get_db_connection()
    cursor = db.cursor()

    cursor.execute("""
        UPDATE hospitals
        SET is_verified = TRUE
        WHERE id = %s
    """, (hospital_id,))

    db.commit()

    cursor.close()
    db.close()

    return redirect(url_for("admin_dashboard"))


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@app.route("/admin-dashboard")
def admin_dashboard():

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # -----------------------------------------------------
    # TOTAL USERS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM users
        WHERE role != 'admin'
    """)

    total_users = cursor.fetchone()["total"]

    # -----------------------------------------------------
    # TOTAL DONORS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM users
        WHERE role = 'donor'
    """)

    total_donors = cursor.fetchone()["total"]

    # -----------------------------------------------------
    # TOTAL HOSPITALS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM hospitals
    """)

    total_hospitals = cursor.fetchone()["total"]

    # -----------------------------------------------------
    # TOTAL BLOOD REQUESTS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM blood_requests
    """)

    total_requests = cursor.fetchone()["total"]

    # -----------------------------------------------------
    # PENDING HOSPITALS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM hospitals
        WHERE is_verified = FALSE
    """)

    pending_hospitals = cursor.fetchone()["total"]

    # -----------------------------------------------------
    # VERIFIED HOSPITALS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM hospitals
        WHERE is_verified = TRUE
    """)

    verified_hospitals = cursor.fetchone()["total"]

    # -----------------------------------------------------
    # HOSPITAL LIST
    # -----------------------------------------------------

    cursor.execute("""
        SELECT
            id,
            name,
            email,
            phone,
            address,
            city,
            is_verified
        FROM hospitals
        ORDER BY id DESC
    """)

    hospitals = cursor.fetchall()

    # -----------------------------------------------------
    # DONOR MANAGEMENT
    # -----------------------------------------------------

    cursor.execute("""
        SELECT
            id,
            name,
            email,
            phone,
            blood_group,
            city,
            is_available
        FROM users
        WHERE role = 'donor'
        ORDER BY id DESC
    """)

    donors = cursor.fetchall()

    # -----------------------------------------------------
    # BLOOD REQUEST MANAGEMENT
    # -----------------------------------------------------

    cursor.execute("""
        SELECT
            br.id,
            br.patient_name,
            br.blood_group,
            br.units_required,
            br.urgency,
            br.contact_phone,
            br.city,
            br.status,
            br.created_at,
            h.name AS hospital_name
        FROM blood_requests br
        LEFT JOIN hospitals h
            ON br.hospital_id = h.id
        ORDER BY br.id DESC
    """)

    blood_requests = cursor.fetchall()

    # -----------------------------------------------------
    # REQUEST STATUS COUNTS
    # -----------------------------------------------------

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM blood_requests
        WHERE status = 'pending'
    """)

    pending_requests = cursor.fetchone()["total"]

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM blood_requests
        WHERE status = 'matched'
    """)

    matched_requests = cursor.fetchone()["total"]

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM blood_requests
        WHERE status = 'fulfilled'
    """)

    fulfilled_requests = cursor.fetchone()["total"]

    cursor.execute("""
        SELECT COUNT(*) AS total
        FROM blood_requests
        WHERE status = 'cancelled'
    """)

    cancelled_requests = cursor.fetchone()["total"]

    # -----------------------------------------------------
    # CLOSE DATABASE
    # -----------------------------------------------------

    cursor.close()
    db.close()

    # -----------------------------------------------------
    # SEND DATA TO ADMIN DASHBOARD
    # -----------------------------------------------------

    return render_template(
        "admin_dashboard.html",

        total_users=total_users,
        total_donors=total_donors,
        total_hospitals=total_hospitals,
        total_requests=total_requests,

        pending_hospitals=pending_hospitals,
        verified_hospitals=verified_hospitals,

        hospitals=hospitals,
        donors=donors,

        blood_requests=blood_requests,

        pending_requests=pending_requests,
        matched_requests=matched_requests,
        fulfilled_requests=fulfilled_requests,
        cancelled_requests=cancelled_requests
    )


# =========================================================
# ADMIN REQUEST DETAILS
# =========================================================

@app.route("/admin/request/<int:request_id>")
def admin_request_details(request_id):

    if "admin_id" not in session:
        return redirect(url_for("admin_login"))

    db = get_db_connection()
    cursor = db.cursor(dictionary=True)

    # Request, hospital and requester information
    cursor.execute("""
        SELECT
            br.*,
            h.name AS hospital_name,
            h.email AS hospital_email,
            h.phone AS hospital_phone,
            h.address AS hospital_address,
            h.city AS hospital_city,
            h.is_verified AS hospital_verified,
            u.name AS requester_name,
            u.email AS requester_email,
            u.phone AS requester_phone
        FROM blood_requests br
        LEFT JOIN hospitals h
            ON br.hospital_id = h.id
        LEFT JOIN users u
            ON br.requester_id = u.id
        WHERE br.id = %s
    """, (request_id,))

    blood_request = cursor.fetchone()

    if not blood_request:
        cursor.close()
        db.close()
        flash("Blood request not found.", "danger")
        return redirect(url_for("admin_dashboard"))

    # Donor response statistics
    cursor.execute("""
        SELECT
            COUNT(*) AS total,
            SUM(response = 'accepted') AS accepted,
            SUM(response = 'pending') AS pending,
            SUM(response = 'declined') AS declined
        FROM donor_responses
        WHERE request_id = %s
    """, (request_id,))

    stats = cursor.fetchone()

    total_donors_notified = stats["total"] or 0
    accepted_donors = stats["accepted"] or 0
    pending_donors = stats["pending"] or 0
    declined_donors = stats["declined"] or 0

    # Donor details
    cursor.execute("""
        SELECT
            dr.donor_id,
            u.name AS donor_name,
            u.blood_group AS donor_blood_group,
            u.phone AS donor_phone,
            u.city AS donor_city,
            u.is_available AS donor_available,
            dr.response,
            dr.responded_at
        FROM donor_responses dr
        LEFT JOIN users u
            ON dr.donor_id = u.id
        WHERE dr.request_id = %s
        ORDER BY dr.id DESC
    """, (request_id,))

    donor_responses = cursor.fetchall()

    cursor.close()
    db.close()

    return render_template(
        "admin_request_details.html",
        blood_request=blood_request,
        total_donors_notified=total_donors_notified,
        accepted_donors=accepted_donors,
        pending_donors=pending_donors,
        declined_donors=declined_donors,
        donor_responses=donor_responses
    )


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    app.run(
        debug=True
    )
