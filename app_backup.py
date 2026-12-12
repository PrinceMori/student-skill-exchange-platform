from flask import Flask, render_template, request, redirect, url_for, session
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash

from config import get_db_connection


app = Flask(__name__)

app.secret_key = "student_skill_exchange_secret_key_2026"


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():
    return render_template("index.html")


# =========================================================
# REGISTER
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        mobile = request.form.get("mobile", "").strip()
        college = request.form.get("college", "").strip()
        course = request.form.get("course", "").strip()
        semester = request.form.get("semester", "").strip()
        password = request.form.get("password", "")
        bio = request.form.get("bio", "").strip()

        if not name or not email or not mobile or not password:

            return render_template(
                "register.html",
                error="Please fill all required fields."
            )

        db = None
        cursor = None

        try:

            db = get_db_connection()
            cursor = db.cursor()

            # Check email
            cursor.execute(
                "SELECT id FROM students WHERE email = %s",
                (email,)
            )

            existing = cursor.fetchone()

            if existing:

                return render_template(
                    "register.html",
                    error="Email already registered."
                )

            password_hash = generate_password_hash(password)

            cursor.execute(
                """
                INSERT INTO students
                (
                    name,
                    email,
                    mobile,
                    college,
                    course,
                    semester,
                    password_hash,
                    bio
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    name,
                    email,
                    mobile,
                    college,
                    course,
                    semester,
                    password_hash,
                    bio
                )
            )

            db.commit()

            return redirect(url_for("login"))

        except Exception as e:

            if db:
                db.rollback()

            return render_template(
                "register.html",
                error="Database error: " + str(e)
            )

        finally:

            if cursor:
                cursor.close()

            if db:
                db.close()

    return render_template("register.html")


# =========================================================
# LOGIN
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not email or not password:

            return render_template(
                "login.html",
                error="Please enter email and password."
            )

        db = None
        cursor = None

        try:

            db = get_db_connection()

            cursor = db.cursor(dictionary=True)

            cursor.execute(
                """
                SELECT *
                FROM students
                WHERE email = %s
                """,
                (email,)
            )

            student = cursor.fetchone()

            if student is None:

                return render_template(
                    "login.html",
                    error="Invalid email or password."
                )

            if student["is_blocked"]:

                return render_template(
                    "login.html",
                    error="Your account is blocked."
                )

            if check_password_hash(
                student["password_hash"],
                password
            ):

                session["user_id"] = student["id"]
                session["user_name"] = student["name"]
                session["user_email"] = student["email"]

                return redirect(url_for("dashboard"))

            return render_template(
                "login.html",
                error="Invalid email or password."
            )

        except Exception as e:

            return render_template(
                "login.html",
                error="Database error: " + str(e)
            )

        finally:

            if cursor:
                cursor.close()

            if db:
                db.close()

    return render_template("login.html")


# =========================================================
# DASHBOARD
# =========================================================

@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    db = None
    cursor = None

    try:

        db = get_db_connection()

        cursor = db.cursor(dictionary=True)

        # Total skills
        cursor.execute(
            "SELECT COUNT(*) AS total FROM skills"
        )

        total_skills = cursor.fetchone()["total"]

        # My skills
        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM student_skills
            WHERE student_id = %s
            """,
            (user_id,)
        )

        my_skills = cursor.fetchone()["total"]

        # Sent requests
        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM exchange_requests
            WHERE sender_id = %s
            """,
            (user_id,)
        )

        sent_requests = cursor.fetchone()["total"]

        # Received requests
        cursor.execute(
            """
            SELECT COUNT(*) AS total
            FROM exchange_requests
            WHERE receiver_id = %s
            """,
            (user_id,)
        )

        received_requests = cursor.fetchone()["total"]

        # Recent received requests
        cursor.execute(
            """
            SELECT
                er.id,
                er.message,
                er.status,
                er.created_at,

                s.name AS sender_name,

                ts.name AS teach_skill,

                ls.name AS learn_skill

            FROM exchange_requests er

            JOIN students s
                ON er.sender_id = s.id

            JOIN skills ts
                ON er.teach_skill_id = ts.id

            JOIN skills ls
                ON er.learn_skill_id = ls.id

            WHERE er.receiver_id = %s

            ORDER BY er.created_at DESC

            LIMIT 10
            """,
            (user_id,)
        )

        requests = cursor.fetchall()

        return render_template(
            "dashboard.html",
            total_skills=total_skills,
            my_skills=my_skills,
            sent_requests=sent_requests,
            received_requests=received_requests,
            requests=requests
        )

    except Exception as e:

        return render_template(
            "dashboard.html",
            total_skills=0,
            my_skills=0,
            sent_requests=0,
            received_requests=0,
            requests=[],
            error="Database error: " + str(e)
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("home"))


# =========================================================
# PROFILE
# =========================================================

@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    db = None
    cursor = None

    try:

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        if request.method == "POST":

            name = request.form.get("name", "").strip()
            mobile = request.form.get("mobile", "").strip()
            college = request.form.get("college", "").strip()
            course = request.form.get("course", "").strip()
            semester = request.form.get("semester", "").strip()
            bio = request.form.get("bio", "").strip()

            if not name or not mobile:

                cursor.execute(
                    "SELECT * FROM students WHERE id = %s",
                    (user_id,)
                )

                student = cursor.fetchone()

                return render_template(
                    "profile.html",
                    student=student,
                    error="Name and mobile are required."
                )

            cursor.execute(
                """
                UPDATE students
                SET
                    name = %s,
                    mobile = %s,
                    college = %s,
                    course = %s,
                    semester = %s,
                    bio = %s
                WHERE id = %s
                """,
                (
                    name,
                    mobile,
                    college,
                    course,
                    semester,
                    bio,
                    user_id
                )
            )

            db.commit()

            session["user_name"] = name

            return redirect(url_for("profile"))

        cursor.execute(
            """
            SELECT *
            FROM students
            WHERE id = %s
            """,
            (user_id,)
        )

        student = cursor.fetchone()

        return render_template(
            "profile.html",
            student=student
        )

    except Exception as e:

        return render_template(
            "profile.html",
            student=None,
            error="Database error: " + str(e)
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# FIND STUDENTS
# =========================================================

@app.route("/find_student")
def find_student():

    if "user_id" not in session:
        return redirect(url_for("login"))

    search = request.args.get("search", "").strip()
    skill_id = request.args.get("skill_id", "").strip()

    db = None
    cursor = None

    try:

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        # Skills dropdown
        cursor.execute(
            """
            SELECT id, name
            FROM skills
            ORDER BY name
            """
        )

        skills = cursor.fetchall()

        query = """
            SELECT DISTINCT
                s.id,
                s.name,
                s.email,
                s.mobile,
                s.college,
                s.course,
                s.semester,
                s.bio
            FROM students s

            LEFT JOIN student_skills ss
                ON s.id = ss.student_id

            LEFT JOIN skills sk
                ON ss.skill_id = sk.id

            WHERE s.id != %s
              AND s.is_blocked = FALSE
        """

        params = [session["user_id"]]
        print("DEBUG CURRENT USER ID:", session["user_id"])

        if search:

            query += """
                AND (
                    s.name LIKE %s
                    OR s.college LIKE %s
                    OR s.course LIKE %s
                    OR sk.name LIKE %s
                )
            """

            search_value = "%" + search + "%"

            params.extend([
                search_value,
                search_value,
                search_value,
                search_value
            ])

        if skill_id:

            query += """
                AND sk.id = %s
              AND ss.skill_type = 'teach'
            """

            params.append(skill_id)

        query += """
            ORDER BY s.name
        """

        cursor.execute(query, params)

        students = cursor.fetchall()

        # Add skills for each student
        for student in students:

            cursor.execute(
                """
                SELECT
                    sk.name,
                    ss.skill_type
                FROM student_skills ss

                JOIN skills sk
                    ON ss.skill_id = sk.id

                WHERE ss.student_id = %s

                ORDER BY sk.name
                """,
                (student["id"],)
            )

            student["skills"] = cursor.fetchall()

        return render_template(
            "find_students.html",
            students=students,
            skills=skills,
            search=search,
            selected_skill=skill_id
        )

    except Exception as e:

        return render_template(
            "find_students.html",
            students=[],
            skills=[],
            search=search,
            selected_skill=skill_id,
            error="Database error: " + str(e)
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# SKILLS
# =========================================================

@app.route("/skills", methods=["GET", "POST"])
def skills():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = session["user_id"]

    db = None
    cursor = None

    try:

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        if request.method == "POST":

            skill_id = request.form.get("skill_id")
            skill_type = request.form.get("skill_type")

            if skill_type not in ["teach", "learn"]:

                return redirect(url_for("skills"))

            if not skill_id:

                return redirect(url_for("skills"))

            try:

                cursor.execute(
                    """
                    INSERT INTO student_skills
                    (
                        student_id,
                        skill_id,
                        skill_type
                    )
                    VALUES (%s, %s, %s)
                    """,
                    (
                        user_id,
                        skill_id,
                        skill_type
                    )
                )

                db.commit()

            except mysql.connector.IntegrityError:

                db.rollback()

            return redirect(url_for("skills"))

        # All skills
        cursor.execute(
            """
            SELECT
                sk.id,
                sk.name,
                sk.description,
                c.name AS category_name
            FROM skills sk

            LEFT JOIN categories c
                ON sk.category_id = c.id

            ORDER BY c.name, sk.name
            """
        )

        all_skills = cursor.fetchall()

        # My skills
        cursor.execute(
            """
            SELECT
                ss.id,
                ss.skill_type,
                sk.name,
                c.name AS category_name
            FROM student_skills ss

            JOIN skills sk
                ON ss.skill_id = sk.id

            LEFT JOIN categories c
                ON sk.category_id = c.id

            WHERE ss.student_id = %s

            ORDER BY sk.name
            """,
            (user_id,)
        )

        my_skills = cursor.fetchall()

        return render_template(
            "skills.html",
            all_skills=all_skills,
            my_skills=my_skills
        )

    except Exception as e:

        return render_template(
            "skills.html",
            all_skills=[],
            my_skills=[],
            error="Database error: " + str(e)
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# DELETE MY SKILL
# =========================================================

@app.route("/delete_skill/<int:skill_id>")
def delete_skill(skill_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    db = None
    cursor = None

    try:

        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute(
            """
            DELETE FROM student_skills
            WHERE id = %s
              AND student_id = %s
            """,
            (
                skill_id,
                session["user_id"]
            )
        )

        db.commit()

    except Exception:

        if db:
            db.rollback()

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()

    return redirect(url_for("skills"))


# =========================================================
# SEND REQUEST
# =========================================================

@app.route("/send_request/<int:receiver_id>", methods=["GET", "POST"])
def send_request(receiver_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    sender_id = session["user_id"]

    if sender_id == receiver_id:

        return redirect(url_for("find_student"))

    db = None
    cursor = None

    try:

        db = get_db_connection()
        cursor = db.cursor(dictionary=True)

        # Receiver
        cursor.execute(
            """
            SELECT *
            FROM students
            WHERE id = %s
              AND is_blocked = FALSE
            """,
            (receiver_id,)
        )

        receiver = cursor.fetchone()

        if not receiver:

            return redirect(url_for("find_student"))

        # Sender teaching skills
        cursor.execute(
            """
            SELECT
                ss.skill_id,
                sk.name
            FROM student_skills ss

            JOIN skills sk
                ON ss.skill_id = sk.id

            WHERE ss.student_id = %s
              AND ss.skill_type = 'teach'

            ORDER BY sk.name
            """,
            (sender_id,)
        )

        teach_skills = cursor.fetchall()

        # Sender learning skills
        cursor.execute(
            """
            SELECT
                ss.skill_id,
                sk.name
            FROM student_skills ss

            JOIN skills sk
                ON ss.skill_id = sk.id

            WHERE ss.student_id = %s
              AND ss.skill_type = 'learn'

            ORDER BY sk.name
            """,
            (sender_id,)
        )

        learn_skills = cursor.fetchall()

        if request.method == "POST":

            teach_skill_id = request.form.get("teach_skill_id")
            learn_skill_id = request.form.get("learn_skill_id")
            message = request.form.get("message", "").strip()

            if not teach_skill_id or not learn_skill_id:

                return render_template(
                    "send_request.html",
                    receiver=receiver,
                    teach_skills=teach_skills,
                    learn_skills=learn_skills,
                    error="Please select both skills."
                )

            # Check sender owns both selected skills
            cursor.execute(
                """
                SELECT COUNT(*) AS total
                FROM student_skills
                WHERE student_id = %s
                  AND skill_id = %s
                  AND skill_type = 'teach'
                """,
                (
                    sender_id,
                    teach_skill_id
                )
            )

            teach_valid = cursor.fetchone()["total"]

            cursor.execute(
                """
                SELECT COUNT(*) AS total
                FROM student_skills
                WHERE student_id = %s
                  AND skill_id = %s
                  AND skill_type = 'learn'
                """,
                (
                    sender_id,
                    learn_skill_id
                )
            )

            learn_valid = cursor.fetchone()["total"]

            if not teach_valid or not learn_valid:

                return render_template(
                    "send_request.html",
                    receiver=receiver,
                    teach_skills=teach_skills,
                    learn_skills=learn_skills,
                    error="Invalid skill selection."
                )

            cursor.execute(
                """
                INSERT INTO exchange_requests
                (
                    sender_id,
                    receiver_id,
                    teach_skill_id,
                    learn_skill_id,
                    message
                )
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    sender_id,
                    receiver_id,
                    teach_skill_id,
                    learn_skill_id,
                    message
                )
            )

            db.commit()

            return redirect(url_for("dashboard"))

        return render_template(
            "send_request.html",
            receiver=receiver,
            teach_skills=teach_skills,
            learn_skills=learn_skills
        )

    except Exception as e:

        if db:
            db.rollback()

        return render_template(
            "send_request.html",
            receiver=receiver if "receiver" in locals() else None,
            teach_skills=teach_skills if "teach_skills" in locals() else [],
            learn_skills=learn_skills if "learn_skills" in locals() else [],
            error="Database error: " + str(e)
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# =========================================================
# REQUEST STATUS
# =========================================================

@app.route("/request/<int:request_id>/<action>")
def request_action(request_id, action):

    if "user_id" not in session:
        return redirect(url_for("login"))

    if action not in ["accepted", "rejected", "completed"]:
        return redirect(url_for("dashboard"))

    db = None
    cursor = None

    try:

        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute(
            """
            UPDATE exchange_requests
            SET status = %s
            WHERE id = %s
              AND receiver_id = %s
            """,
            (
                action,
                request_id,
                session["user_id"]
            )
        )

        db.commit()

    except Exception:

        if db:
            db.rollback()

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()

    return redirect(url_for("dashboard"))


# =========================================================
# RUN APP
# =========================================================

if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True
    )
