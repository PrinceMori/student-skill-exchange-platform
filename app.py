from flask import Flask, render_template, request, redirect, url_for, session, jsonify, abort, Response
from werkzeug.utils import secure_filename
import os
import uuid
import psycopg
from psycopg.rows import dict_row
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import date

app = Flask(__name__)
# Vercel > Settings > Environment Variables ma SECRET_KEY nakho
app.secret_key = os.environ["SECRET_KEY"]

# Profile photo upload settings (photos Neon database ma save thay che)
ALLOWED_PHOTO_EXTENSIONS = {"jpg", "jpeg", "png", "webp"}
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024  # Vercel request limit mate 4 MB

def allowed_photo(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_PHOTO_EXTENSIONS
    )


def get_db_connection():
    # DATABASE_URL = Neon ni connection string
    return psycopg.connect(os.environ["DATABASE_URL"], prepare_threshold=None)


@app.route("/static/uploads/profile_photos/<filename>")
def profile_photo_file(filename):
    with get_db_connection() as db:
        row = db.execute(
            "SELECT mime_type, data FROM profile_photos WHERE filename=%s",
            (filename,)
        ).fetchone()

    if not row:
        abort(404)

    return Response(bytes(row[1]), mimetype=row[0])


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        mobile = request.form.get("mobile", "")
        college = request.form.get("college", "")
        course = request.form.get("course", "")
        semester = request.form.get("semester", "")
        bio = request.form.get("bio", "")
        password = request.form["password"]

        db = None
        cursor = None

        try:
            db = get_db_connection()
            cursor = db.cursor()

            password_hash = generate_password_hash(password)

            cursor.execute("""
                INSERT INTO students
                (name, email, mobile, college, course, semester, password_hash, bio)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                name, email, mobile, college,
                course, semester, password_hash, bio
            ))

            db.commit()
            return redirect(url_for("login"))

        except Exception as e:
            print("REGISTER ERROR:", e)
            return render_template("register.html", error=str(e))

        finally:
            if cursor:
                cursor.close()
            if db:
                db.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        db = None
        cursor = None

        try:
            db = get_db_connection()
            cursor = db.cursor(row_factory=dict_row)

            cursor.execute(
                "SELECT * FROM students WHERE LOWER(email)=LOWER(%s)",
                (email,)
            )

            student = cursor.fetchone()

            if student and check_password_hash(
                student["password_hash"], password
            ):
                session["user_id"] = student["id"]
                session["user_name"] = student["name"]
                return redirect(url_for("dashboard"))

            return render_template(
                "login.html",
                error="Invalid email or password."
            )

        except Exception as e:
            print("LOGIN ERROR:", e)
            return render_template("login.html", error=str(e))

        finally:
            if cursor:
                cursor.close()
            if db:
                db.close()

    return render_template("login.html")


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/profile", methods=["GET", "POST"])
def profile():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        cursor.execute(
            "SELECT * FROM students WHERE id=%s",
            (user_id,)
        )

        student = cursor.fetchone()

        if not student:
            session.clear()
            return redirect(url_for("login"))

        if request.method == "POST":

            # Existing profile details
            name = request.form.get("name", "").strip()
            mobile = request.form.get("mobile", "").strip()
            college = request.form.get("college", "").strip()
            course = request.form.get("course", "").strip()
            semester = request.form.get("semester", "").strip()
            bio = request.form.get("bio", "").strip()

            # Keep old values if fields are not submitted
            name = name or student["name"]
            mobile = mobile or student["mobile"]
            college = college or student["college"] or ""
            course = course or student["course"] or ""
            semester = semester or student["semester"] or ""
            bio = bio or student["bio"] or ""

            # Existing photo
            photo_filename = student.get("profile_photo")

            photo = request.files.get("profile_photo")

            if photo and photo.filename:

                if not allowed_photo(photo.filename):
                    return render_template(
                        "profile.html",
                        student=student,
                        error="Please select JPG, JPEG, PNG or WEBP image."
                    )

                extension = photo.filename.rsplit(".", 1)[1].lower()

                new_filename = str(uuid.uuid4()) + "." + extension

                mime_type = "image/jpeg" if extension in ("jpg", "jpeg") else "image/" + extension

                cursor.execute(
                    "INSERT INTO profile_photos (filename, mime_type, data) VALUES (%s, %s, %s)",
                    (new_filename, mime_type, photo.read())
                )

                # Save relative path in database
                photo_filename = (
                    "uploads/profile_photos/" + new_filename
                )

            cursor.execute("""
                UPDATE students
                SET
                    name=%s,
                    mobile=%s,
                    college=%s,
                    course=%s,
                    semester=%s,
                    bio=%s,
                    profile_photo=%s
                WHERE id=%s
            """, (
                name,
                mobile,
                college,
                course,
                semester,
                bio,
                photo_filename,
                user_id
            ))

            db.commit()

            session["user_name"] = name

            return redirect(url_for("profile"))

        return render_template(
            "profile.html",
            student=student
        )

    except Exception as e:

        if db:
            db.rollback()

        print("PROFILE ERROR:", e)

        return render_template(
            "profile.html",
            student=student if "student" in locals() else {},
            error=str(e)
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


@app.route("/skills", methods=["GET", "POST"])
def skills():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        if request.method == "POST":
            skill_id = request.form["skill_id"]
            skill_type = request.form["skill_type"]

            cursor.execute("""
                SELECT id
                FROM student_skills
                WHERE student_id=%s
                AND skill_id=%s
                AND skill_type=%s
            """, (user_id, skill_id, skill_type))

            if not cursor.fetchone():
                cursor.execute("""
                    INSERT INTO student_skills
                    (student_id, skill_id, skill_type)
                    VALUES (%s, %s, %s)
                """, (user_id, skill_id, skill_type))

                db.commit()

        cursor.execute("""
            SELECT id, name
            FROM skills
            ORDER BY name
        """)
        all_skills = cursor.fetchall()

        cursor.execute("""
            SELECT
                ss.id,
                s.name,
                ss.skill_type
            FROM student_skills ss
            JOIN skills s
                ON ss.skill_id=s.id
            WHERE ss.student_id=%s
            ORDER BY ss.id DESC
        """, (user_id,))

        my_skills = cursor.fetchall()

        return render_template(
            "skills.html",
            all_skills=all_skills,
            my_skills=my_skills
        )

    except Exception as e:
        print("SKILLS ERROR:", e)
        return render_template(
            "skills.html",
            all_skills=[],
            my_skills=[],
            error=str(e)
        )

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()


@app.route("/delete_skill/<int:skill_id>")
def delete_skill(skill_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute("""
            DELETE FROM student_skills
            WHERE id=%s AND student_id=%s
        """, (skill_id, user_id))

        db.commit()

    except Exception as e:
        print("DELETE SKILL ERROR:", e)

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()

    return redirect(url_for("skills"))


@app.route("/find_student", methods=["GET", "POST"])
def find_student():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])
    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        cursor.execute("SELECT id, name FROM skills ORDER BY name")
        all_skills = cursor.fetchall()

        selected_skill = request.args.get("skill_id", "").strip()
        search = request.args.get("search", "").strip()

        query = """
            SELECT DISTINCT
                st.id,
                st.name,
                st.college,
                st.course,
                st.semester,
                st.bio,
                st.profile_photo
            FROM students st
            WHERE st.id != %s
              AND st.is_blocked IS NOT TRUE
        """
        params = [user_id]

        if selected_skill:
            query += """
                AND EXISTS (
                    SELECT 1
                    FROM student_skills ss
                    WHERE ss.student_id = st.id
                      AND ss.skill_id = %s
                      AND ss.skill_type = 'teach'
                )
            """
            params.append(selected_skill)

        if search:
            like_search = "%" + search + "%"
            query += """
                AND (
                    st.name ILIKE %s
                    OR COALESCE(st.college, '') ILIKE %s
                    OR COALESCE(st.course, '') ILIKE %s
                    OR EXISTS (
                        SELECT 1
                        FROM student_skills ss2
                        JOIN skills s2 ON s2.id = ss2.skill_id
                        WHERE ss2.student_id = st.id
                          AND s2.name ILIKE %s
                    )
                )
            """
            params.extend([
                like_search, like_search, like_search, like_search
            ])

        query += " ORDER BY st.name"
        cursor.execute(query, tuple(params))
        students = cursor.fetchall()

        for student in students:
            cursor.execute("""
                SELECT s.name, ss.skill_type
                FROM student_skills ss
                JOIN skills s ON s.id = ss.skill_id
                WHERE ss.student_id = %s
                ORDER BY s.name
            """, (student["id"],))
            student["skills"] = cursor.fetchall()

        return render_template(
            "find_students.html",
            skills=all_skills,
            students=students,
            search=search,
            skill_id=selected_skill
        )

    except Exception as e:
        print("FIND STUDENT ERROR:", e)
        return render_template(
            "find_students.html",
            skills=[],
            students=[],
            search=request.args.get("search", ""),
            skill_id=request.args.get("skill_id", ""),
            error="Could not search students. Check the application console."
        )

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()


@app.route("/send_request/<int:receiver_id>", methods=["GET", "POST"])
def send_request(receiver_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    sender_id = int(session["user_id"])

    db = None
    cursor = None
    receiver = None
    teach_skills = []
    learn_skills = []

    try:
        # Prevent sending request to yourself
        if sender_id == receiver_id:
            return redirect(url_for("find_student"))

        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        # Get receiver details
        cursor.execute(
            "SELECT id, name FROM students WHERE id=%s",
            (receiver_id,)
        )
        receiver = cursor.fetchone()

        if not receiver:
            return redirect(url_for("find_student"))

        # Get teaching skills
        cursor.execute("""
            SELECT ss.skill_id, s.name
            FROM student_skills ss
            JOIN skills s ON ss.skill_id = s.id
            WHERE ss.student_id=%s
            AND ss.skill_type='teach'
        """, (sender_id,))

        teach_skills = cursor.fetchall()

        # Get learning skills
        cursor.execute("""
            SELECT ss.skill_id, s.name
            FROM student_skills ss
            JOIN skills s ON ss.skill_id = s.id
            WHERE ss.student_id=%s
            AND ss.skill_type='learn'
        """, (sender_id,))

        learn_skills = cursor.fetchall()

        if request.method == "POST":

            message = request.form.get("message", "").strip()

            # Check skills
            if not teach_skills or not learn_skills:
                return render_template(
                    "send_request.html",
                    receiver=receiver,
                    teach_skills=teach_skills,
                    learn_skills=learn_skills,
                    error="You need at least one skill you can teach and one skill you want to learn."
                )

            teach_skill_id = teach_skills[0]["skill_id"]
            learn_skill_id = learn_skills[0]["skill_id"]

            # Check duplicate requests in both directions
            cursor.execute("""
                SELECT id, status
                FROM exchange_requests
                WHERE (
                    (sender_id=%s AND receiver_id=%s)
                    OR
                    (sender_id=%s AND receiver_id=%s)
                )
                AND status IN ('pending', 'accepted', 'completed')
                LIMIT 1
            """, (
                sender_id,
                receiver_id,
                receiver_id,
                sender_id
            ))

            existing_request = cursor.fetchone()

            if existing_request:
                return render_template(
                    "send_request.html",
                    receiver=receiver,
                    teach_skills=teach_skills,
                    learn_skills=learn_skills,
                    error="An exchange request already exists with this student. You cannot send another request."
                )

            # Insert new request
            cursor.execute("""
                INSERT INTO exchange_requests
                (
                    sender_id,
                    receiver_id,
                    teach_skill_id,
                    learn_skill_id,
                    message,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, 'pending')
            """, (
                sender_id,
                receiver_id,
                teach_skill_id,
                learn_skill_id,
                message
            ))

            db.commit()

            return redirect(url_for("dashboard"))

        return render_template(
            "send_request.html",
            receiver=receiver,
            teach_skills=teach_skills,
            learn_skills=learn_skills
        )

    except Exception as e:

        print("SEND REQUEST ERROR:", e)

        return render_template(
            "send_request.html",
            receiver=receiver,
            teach_skills=teach_skills,
            learn_skills=learn_skills,
            error=str(e)
        )

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()



@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])
    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        # 1. Student Details
        cursor.execute("""
            SELECT *
            FROM students
            WHERE id = %s
        """, (user_id,))
        student = cursor.fetchone()

        # 2. Total Available Skills
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM skills
        """)
        total_skills = cursor.fetchone()["total"]

        # 3. My Skills Count
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM student_skills
            WHERE student_id = %s
        """, (user_id,))
        my_skills_count = cursor.fetchone()["total"]

        # 4. Sent Requests Count
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM exchange_requests
            WHERE sender_id = %s
        """, (user_id,))
        sent_requests = cursor.fetchone()["total"]

        # 5. Received Pending Requests Count
        cursor.execute("""
            SELECT COUNT(*) AS total
            FROM exchange_requests
            WHERE receiver_id = %s
            AND status = 'pending'
        """, (user_id,))
        received_requests_count = cursor.fetchone()["total"]

        # 6. Notification Count
        cursor.execute("""
            SELECT COUNT(*) AS notification_count
            FROM exchange_requests
            WHERE receiver_id = %s
            AND status = 'pending'
        """, (user_id,))
        notification_count = cursor.fetchone()["notification_count"]

        # 7. Received Requests
        cursor.execute("""
            SELECT
                er.id,
                er.sender_id,
                er.message,
                er.status,
                s.name AS sender_name,
                teach.name AS teach_skill,
                learn.name AS learn_skill
            FROM exchange_requests er
            JOIN students s ON er.sender_id = s.id
            JOIN skills teach ON er.teach_skill_id = teach.id
            JOIN skills learn ON er.learn_skill_id = learn.id
            WHERE er.receiver_id = %s
            ORDER BY er.id DESC
        """, (user_id,))
        requests = cursor.fetchall()

        # 8. Accepted Exchanges for Chat
        cursor.execute("""
            SELECT
                er.id,
                er.sender_id,
                er.receiver_id,
                er.status,
                sender.name AS sender_name,
                receiver.name AS receiver_name,
                teach.name AS teach_skill,
                learn.name AS learn_skill
            FROM exchange_requests er
            JOIN students sender ON sender.id = er.sender_id
            JOIN students receiver ON receiver.id = er.receiver_id
            JOIN skills teach ON teach.id = er.teach_skill_id
            JOIN skills learn ON learn.id = er.learn_skill_id
            WHERE (er.sender_id = %s OR er.receiver_id = %s)
            AND er.status IN ('accepted', 'completed')
            ORDER BY er.id DESC
        """, (user_id, user_id))
        accepted_exchanges = cursor.fetchall()

        return render_template(
            "dashboard.html",
            student=student,
            total_skills=total_skills,
            my_skills_count=my_skills_count,
            sent_requests=sent_requests,
            received_requests_count=received_requests_count,
            notification_count=notification_count,
            requests=requests,
            accepted_exchanges=accepted_exchanges
        )

    except Exception as e:
        print("DASHBOARD ERROR:", e)
        return "Dashboard error. Check Flask terminal.", 500

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()


@app.route("/notifications")
def notifications():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        cursor.execute("""
            SELECT
                er.id,
                er.sender_id,
                er.receiver_id,
                er.created_at,
                er.message,
                er.status,
                s.name AS sender_name,
                teach.name AS teach_skill,
                learn.name AS learn_skill
            FROM exchange_requests er
            JOIN students s ON er.sender_id = s.id
            JOIN skills teach ON er.teach_skill_id = teach.id
            JOIN skills learn ON er.learn_skill_id = learn.id
            WHERE er.receiver_id = %s
            ORDER BY er.id DESC
        """, (user_id,))

        notifications = cursor.fetchall()

        return render_template(
            "notifications.html",
            notifications=notifications,
            requests=notifications
        )

    except Exception as e:
        print("NOTIFICATIONS ERROR:", e)
        return "Notifications page error. Check Flask terminal.", 500

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()


@app.route("/sent_requests")
def sent_requests():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])
    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        cursor.execute("""
            SELECT
                er.id,
                er.message,
                er.status,
                er.created_at,
                sender.name AS sender_name,
                receiver.name AS receiver_name,
                teach.name AS teach_skill,
                learn.name AS learn_skill
            FROM exchange_requests er
            JOIN students sender ON sender.id = er.sender_id
            JOIN students receiver ON receiver.id = er.receiver_id
            JOIN skills teach ON teach.id = er.teach_skill_id
            JOIN skills learn ON learn.id = er.learn_skill_id
            WHERE er.sender_id = %s
            ORDER BY er.created_at DESC, er.id DESC
        """, (user_id,))

        requests_list = cursor.fetchall()

        return render_template(
            "sent_requests.html",
            requests=requests_list,
            sent_requests=requests_list
        )

    except Exception as e:
        print("SENT REQUESTS ERROR:", e)
        return "Sent Requests page error. Check the Flask terminal.", 500

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()


@app.route("/accepted_exchanges")
def accepted_exchanges():
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])
    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        cursor.execute("""
            SELECT
                er.id,
                er.status,
                er.created_at,
                er.message,
                CASE WHEN er.sender_id = %s THEN receiver.name
                     ELSE sender.name END AS partner_name,
                CASE WHEN er.sender_id = %s THEN learn.name
                     ELSE teach.name END AS teach_skill,
                CASE WHEN er.sender_id = %s THEN teach.name
                     ELSE learn.name END AS learn_skill
            FROM exchange_requests er
            JOIN students sender ON sender.id = er.sender_id
            JOIN students receiver ON receiver.id = er.receiver_id
            JOIN skills teach ON teach.id = er.teach_skill_id
            JOIN skills learn ON learn.id = er.learn_skill_id
            WHERE (er.sender_id = %s OR er.receiver_id = %s)
              AND er.status IN ('accepted', 'completed')
            ORDER BY er.created_at DESC
        """, (user_id, user_id, user_id, user_id, user_id))

        exchanges = cursor.fetchall()

        return render_template(
            "accepted_exchanges.html",
            exchanges=exchanges
        )

    except Exception as e:
        print("ACCEPTED EXCHANGES ERROR:", e)
        return "Accepted Exchanges page error. Check the Flask terminal.", 500

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()



@app.route("/request/<int:request_id>/<action>", methods=["POST"])
def request_action(request_id, action):
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])
    action = action.lower()

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor()

        if action == "accepted":
            cursor.execute("""
                UPDATE exchange_requests
                SET status = 'accepted'
                WHERE id = %s
                  AND receiver_id = %s
                  AND status = 'pending'
            """, (request_id, user_id))

        elif action == "rejected":
            cursor.execute("""
                UPDATE exchange_requests
                SET status = 'rejected'
                WHERE id = %s
                  AND receiver_id = %s
                  AND status = 'pending'
            """, (request_id, user_id))

        else:
            return redirect(url_for("notifications"))

        db.commit()


        print("Updated rows:", cursor.rowcount)
        print("Request ID:", request_id)
        print("Logged-in User ID:", user_id)


        return redirect(url_for("notifications"))

    except Exception as e:
        print("REQUEST ACTION ERROR:", e)
        return redirect(url_for("notifications"))

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()



@app.route("/complete_exchange/<int:request_id>", methods=["POST"])
def complete_exchange(request_id):
    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])
    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute("""
            UPDATE exchange_requests
            SET status = 'completed'
            WHERE id = %s
              AND (sender_id = %s OR receiver_id = %s)
              AND status = 'accepted'
        """, (request_id, user_id, user_id))

        db.commit()

        return redirect(url_for("accepted_exchanges"))

    except Exception as e:
        print("COMPLETE EXCHANGE ERROR:", e)
        return redirect(url_for("accepted_exchanges"))

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()


@app.route("/chat/<int:receiver_id>", methods=["GET", "POST"])
def chat(receiver_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    sender_id = int(session["user_id"])

    db = get_db_connection()
    cursor = db.cursor(row_factory=dict_row)

    try:

        # Receiver details
        cursor.execute("""
            SELECT id, name, profile_photo
            FROM students
            WHERE id = %s
        """, (receiver_id,))

        receiver = cursor.fetchone()

        if not receiver:
            return "Student not found", 404

        # Send message
        if request.method == "POST":

            message = request.form.get("message", "").strip()

            if message:
                cursor.execute("""
                    INSERT INTO messages
                    (sender_id, receiver_id, message)
                    VALUES (%s, %s, %s)
                """, (sender_id, receiver_id, message))

                db.commit()

            return redirect(url_for("chat", receiver_id=receiver_id))

        # Get messages with sender photo
        cursor.execute("""
            SELECT
                m.id,
                m.sender_id,
                m.receiver_id,
                m.message,
                m.created_at,
                s.name AS sender_name,
                s.profile_photo AS sender_photo
            FROM messages m
            LEFT JOIN students s
                ON m.sender_id = s.id
            WHERE
                (m.sender_id = %s AND m.receiver_id = %s)
                OR
                (m.sender_id = %s AND m.receiver_id = %s)
            ORDER BY m.created_at ASC
        """, (sender_id, receiver_id, receiver_id, sender_id))

        messages = cursor.fetchall()

        # Current student details
        cursor.execute("""
            SELECT id, name, profile_photo
            FROM students
            WHERE id = %s
        """, (sender_id,))

        current_student = cursor.fetchone()

        return render_template(
            "chat.html",
            messages=messages,
            receiver=receiver,
            current_student=current_student,
            sender_id=sender_id
        )

    finally:
        cursor.close()
        db.close()


@app.route("/chat_updates/<int:receiver_id>")
def chat_updates(receiver_id):

    if "user_id" not in session:
        return jsonify({"error": "Please login"}), 401

    sender_id = int(session["user_id"])
    after_id = request.args.get("after_id", 0, type=int)

    db = None
    cursor = None

    try:

        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        cursor.execute("""
            SELECT
                m.id,
                m.sender_id,
                m.receiver_id,
                m.message,
                m.created_at,
                s.name AS sender_name,
                s.profile_photo AS sender_photo
            FROM messages m
            LEFT JOIN students s
                ON m.sender_id = s.id
            WHERE
                (
                    (m.sender_id = %s AND m.receiver_id = %s)
                    OR
                    (m.sender_id = %s AND m.receiver_id = %s)
                )
                AND m.id > %s
            ORDER BY m.id ASC
        """, (sender_id, receiver_id, receiver_id, sender_id, after_id))

        messages = cursor.fetchall()

        result = []

        for msg in messages:

            photo_url = ""

            if msg["sender_photo"]:
                photo_filename = msg["sender_photo"].split("/")[-1]

                photo_url = url_for(
                    "static",
                    filename="uploads/profile_photos/" + photo_filename
                )

            result.append({
                "id": msg["id"],
                "sender_id": msg["sender_id"],
                "sender_name": msg["sender_name"] or "Student",
                "sender_photo_url": photo_url,
                "message": msg["message"],
                "created_at": str(msg["created_at"])
            })

        return jsonify(result)

    except Exception as e:

        print("CHAT UPDATE ERROR:", e)

        return jsonify({"error": str(e)}), 500

    finally:

        if cursor:
            cursor.close()

        if db:
            db.close()


# ==========================================
# SCHEDULE ONLINE CLASS
# ==========================================

@app.route("/schedule_class/<int:exchange_id>", methods=["GET", "POST"])
def schedule_class(exchange_id):

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])
    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        # Check accepted exchange and identify the skill
        cursor.execute("""
            SELECT
                er.id,
                er.sender_id,
                er.receiver_id,
                er.teach_skill_id,
                er.learn_skill_id,
                CASE
                    WHEN er.sender_id = %s THEN receiver.name
                    ELSE sender.name
                END AS partner_name,
                CASE
                    WHEN er.sender_id = %s THEN er.receiver_id
                    ELSE er.sender_id
                END AS partner_id,
                CASE
                    WHEN er.sender_id = %s THEN teach.name
                    ELSE learn.name
                END AS skill_name
            FROM exchange_requests er
            JOIN students sender ON sender.id = er.sender_id
            JOIN students receiver ON receiver.id = er.receiver_id
            JOIN skills teach ON teach.id = er.teach_skill_id
            JOIN skills learn ON learn.id = er.learn_skill_id
            WHERE er.id = %s
              AND (er.sender_id = %s OR er.receiver_id = %s)
              AND er.status = 'accepted'
        """, (
            user_id, user_id, user_id,
            exchange_id, user_id, user_id
        ))

        exchange = cursor.fetchone()

        if not exchange:
            return "Accepted exchange not found.", 404

        if request.method == "POST":

            class_title = request.form.get("class_title", "").strip()
            class_date = request.form.get("class_date", "")
            class_time = request.form.get("class_time", "")
            platform = request.form.get("meeting_platform", "")
            meeting_link = request.form.get("meeting_link", "").strip()

            if not all([
                class_title, class_date, class_time,
                platform, meeting_link
            ]):
                        return render_template(
            "schedule_class.html",
            exchange=exchange,
            today=date.today().isoformat()
        )

            if platform not in ["Google Meet", "Zoom"]:
                return render_template(
                    "schedule_class.html",
                    exchange=exchange,
today=date.today().isoformat(),
                    error="Please select Google Meet or Zoom."
                )

            if not meeting_link.startswith("https://"):
                return render_template(
                    "schedule_class.html",
                    exchange=exchange,
                    error="Please enter a valid HTTPS meeting link."
                )

            # Skill taught by the logged-in student
            if user_id == exchange["sender_id"]:
                skill_id = exchange["teach_skill_id"]
            else:
                skill_id = exchange["learn_skill_id"]

            cursor.execute("""
                INSERT INTO scheduled_classes (
                    exchange_request_id,
                    organizer_id,
                    invited_student_id,
                    skill_id,
                    class_title,
                    class_date,
                    class_time,
                    meeting_platform,
                    meeting_link,
                    status
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, 'pending')
            """, (
                exchange_id,
                user_id,
                exchange["partner_id"],
                skill_id,
                class_title,
                class_date,
                class_time,
                platform,
                meeting_link
            ))

            db.commit()
            print("SCHEDULE TEMPLATE PATH:", app.jinja_env.get_template("schedule_class.html").filename)

            return redirect(url_for("my_classes"))

        return render_template(
            "schedule_class.html",
            exchange=exchange
        )

    except Exception as e:
        if db:
            db.rollback()

        print("SCHEDULE CLASS ERROR:", e)
        return "Schedule Class error: " + str(e), 500

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()


# ==========================================
# MY SCHEDULED CLASSES
# ==========================================

@app.route("/my_classes")
def my_classes():

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])
    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor(row_factory=dict_row)

        cursor.execute("""
            SELECT
                sc.*,
                organizer.name AS organizer_name,
                invited.name AS invited_name,
                sk.name AS skill_name
            FROM scheduled_classes sc
            JOIN students organizer
                ON organizer.id = sc.organizer_id
            JOIN students invited
                ON invited.id = sc.invited_student_id
            JOIN skills sk
                ON sk.id = sc.skill_id
            WHERE sc.organizer_id = %s
               OR sc.invited_student_id = %s
            ORDER BY sc.class_date DESC, sc.class_time DESC
        """, (user_id, user_id))

        classes = cursor.fetchall()

        return render_template(
            "my_classes.html",
            classes=classes,
            user_id=user_id
        )

    except Exception as e:
        print("MY CLASSES ERROR:", e)
        return "My Classes error: " + str(e), 500

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()


# ==========================================
# ACCEPT / REJECT CLASS INVITATION
# ==========================================

@app.route("/class_invitation/<int:class_id>/<action>", methods=["POST"])
def class_invitation(class_id, action):

    if "user_id" not in session:
        return redirect(url_for("login"))

    user_id = int(session["user_id"])

    if action not in ["accepted", "rejected"]:
        return redirect(url_for("my_classes"))

    db = None
    cursor = None

    try:
        db = get_db_connection()
        cursor = db.cursor()

        cursor.execute("""
            UPDATE scheduled_classes
            SET status = %s
            WHERE id = %s
              AND invited_student_id = %s
              AND status = 'pending'
        """, (action, class_id, user_id))

        db.commit()

        return redirect(url_for("my_classes"))

    except Exception as e:
        if db:
            db.rollback()

        print("CLASS INVITATION ERROR:", e)
        return "Class invitation error: " + str(e), 500

    finally:
        if cursor:
            cursor.close()
        if db:
            db.close()

@app.route("/sitemap.xml")
def sitemap():
    xml = '<?xml version="1.0" encoding="UTF-8"?>'
    xml += '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
    for path in ["/", "/login", "/register"]:
        xml += "<url><loc>https://" + request.host + path + "</loc></url>"
    xml += "</urlset>"
    return Response(xml, mimetype="application/xml")

if __name__ == "__main__":
    app.run(debug=True)