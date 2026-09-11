import os
from flask import Flask, render_template, request, session, jsonify, url_for, redirect
from pymongo import MongoClient
from email.message import EmailMessage
from datetime import datetime, timedelta
import smtplib
import random
import re
import bcrypt
from flask import flash
from flask_wtf.csrf import CSRFProtect

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-change-in-production")
app.permanent_session_lifetime = timedelta(hours=24)

csrf = CSRFProtect(app)

from resetpassword_updated import reset_bp
from payment import payment_bp
app.register_blueprint(reset_bp)
app.register_blueprint(payment_bp)

# MongoDB connection
client = MongoClient("mongodb+srv://naveen_03:Navi630599@mruhevents.0a6psmx.mongodb.net/?appName=MRUHEVENTS")
student_db = client["studentinformation"]
user_collection = student_db["student"]
event_db = client["eventregistration"]
events_collection = event_db["events"]
feedback_db = client['feedback']
feedback_collection = feedback_db['contactform']
# Email configuration
SENDER_EMAIL = "mruhevents@gmail.com"
SENDER_PASSWORD = "rwffgmvnlbsulkva"  # Gmail App Password
#login route

@app.route("/")
def index():
    return render_template("login.html")

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']

        user = user_collection.find_one({"email": email})

        if user:
            stored_hash = user['password'].encode('utf-8')  # stored as bcrypt string
            if bcrypt.checkpw(password.encode('utf-8'), stored_hash):
                session['user'] = email
                flash('✅ Login successful', 'success')
                return redirect(url_for('home'))
            else:
                flash('❌ Incorrect password.', 'error')
        else:
            flash('❌ Email not found.', 'error')
        return redirect(url_for('login'))

    return render_template("login.html")


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for("login"))
# OTP Sending Route
@app.route("/send-otp", methods=["POST"])
@csrf.exempt
def send_otp():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()

    if not email:
        return jsonify({"message": "❌ Email is required."}), 400

    if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
        return jsonify({"message": "❌ Invalid email format."}), 400

    # Check if email already exists
    if user_collection.find_one({"email": email}):
        return jsonify({"message": "❌ Email already registered."}), 409

    now = datetime.now()

    # Check for 2-minute cooldown
    last_sent_time = session.get("last_otp_time")
    if last_sent_time:
        try:
            elapsed = now - datetime.strptime(last_sent_time, "%Y-%m-%d %H:%M:%S")
            if elapsed.total_seconds() < 120:
                remaining = 120 - int(elapsed.total_seconds())
                return jsonify({"message": f"⏳ Wait {remaining} seconds before resending OTP."}), 429
        except Exception:
            pass

    # Generate OTP and store in session
    otp = str(random.randint(100000, 999999))
    session["otp"] = otp
    session["otp_email"] = email
    session["last_otp_time"] = now.strftime("%Y-%m-%d %H:%M:%S")
    session.modified = True

    # Send email
    try:
        msg = EmailMessage()
        msg["Subject"] = "Your OTP for Event Registration"
        msg["From"] = SENDER_EMAIL
        msg["To"] = email
        msg.set_content(f"Your OTP is: {otp}")

        with smtplib.SMTP_SSL("smtp.gmail.com", 465) as smtp:
            smtp.login(SENDER_EMAIL, SENDER_PASSWORD)
            smtp.send_message(msg)

        return jsonify({"message": "✅ OTP sent successfully!"})
    except Exception as e:
        print("Email sending error:", e)
        return jsonify({"message": f"❌ Failed to send OTP: {str(e)}"}), 500

# Registration route
@app.route("/login1", methods=["POST"])
def login1():
    name = request.form.get("name", "").strip()
    rollno = request.form.get("rollno", "").strip()
    email = request.form.get("email", "").strip().lower()
    entered_otp = request.form.get("otp", "").strip()
    year = request.form.get("year", "").strip()
    branch = request.form.get("branch", "").strip()
    password = request.form.get("password", "")
    re_password = request.form.get("re_password", "")

    # Input validation
    if not all([name, rollno, email, entered_otp, year, branch, password, re_password]):
        return "❌ All fields are required.", 400

    if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
        return "❌ Invalid email format.", 400

    if len(password) < 8:
        return "❌ Password must be at least 8 characters.", 400

    if not re.search(r'[A-Z]', password) or not re.search(r'[a-z]', password) or not re.search(r'\d', password):
        return "❌ Password must contain uppercase, lowercase, and number.", 400

    # OTP validation
    saved_otp = str(session.get("otp", "")).strip()
    saved_email = str(session.get("otp_email", "")).strip().lower()

    if not saved_otp or not saved_email:
        return "❌ Session expired or OTP not requested. Please request a new OTP.", 400

    if entered_otp != saved_otp or email != saved_email:
        return "❌ Incorrect OTP or mismatched email.", 400

    # Password match check
    if password != re_password:
        return "❌ Passwords do not match.", 400

    # Hash password
    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt())

    # Atomic upsert to prevent race condition
    user_data = {
        "name": name,
        "rollno": rollno,
        "email": email,
        "year": year,
        "branch": branch,
        "password": hashed.decode('utf-8')
    }
    
    result = user_collection.update_one(
        {"email": email},
        {"$setOnInsert": user_data},
        upsert=True
    )
    
    if result.upserted_id is None:
        return "❌ Email already exists. Please login instead.", 409
    
    session.clear()
    return render_template('login.html')
#reset password route

# Serve registration form
@app.route("/register")
def register():
    return render_template("register.html")

# Terms route
@app.route("/terms")
def terms():
    return render_template("T&C.html")
######################################
#main page route
@app.route('/home')
def home():
    return render_template("main.html")
@app.route('/eventregistration')
def eventregistration():
    return render_template('eventregistration.html') 
TIME_GAP = timedelta(minutes=5)
@app.route('/register2', methods=['POST'])
@csrf.exempt
def register2():
    data = request.get_json()
    rollno = data.get("rollno", "").strip()

    if not rollno:
        return jsonify({'success': False, 'message': 'Missing roll number'}), 400

    # Validate required fields
    required_fields = ['name', 'branch', 'event', 'date', 'teamSize', 'amountPaid']
    for field in required_fields:
        if not data.get(field):
            return jsonify({'success': False, 'message': f'Missing required field: {field}'}), 400

    # Validate amountPaid
    try:
        amount_paid = int(data['amountPaid'])
        if amount_paid < 0:
            return jsonify({'success': False, 'message': 'Invalid amount'}), 400
    except ValueError:
        return jsonify({'success': False, 'message': 'Invalid amount format'}), 400

    # Validate date format
    try:
        event_date = datetime.strptime(data['date'], "%Y-%m-%d")
        if event_date > datetime.now() + timedelta(days=365):
            return jsonify({'success': False, 'message': 'Invalid date'}), 400
    except ValueError:
        return jsonify({'success': False, 'message': 'Invalid date format (use YYYY-MM-DD)'}), 400

    now = datetime.now()

    # Check last submission for same roll number
    last_submission = events_collection.find_one(
        {"rollno": rollno},
        sort=[("submitted_at", -1)]
    )
    if last_submission and "submitted_at" in last_submission:
        if now - last_submission["submitted_at"] < TIME_GAP:
            wait_time = TIME_GAP - (now - last_submission["submitted_at"])
            return jsonify({
                'success': False,
                'message': f"Please wait {int(wait_time.total_seconds() // 60)} minute(s) before submitting again."
            }), 429

    try:
        # Parse and validate fields
        data['date'] = event_date
        data['amountPaid'] = amount_paid
        data['submitted_at'] = now
        data['rollno'] = rollno
        data['name'] = data['name'].strip()
        data['branch'] = data['branch'].strip()
        data['event'] = data['event'].strip()

        events_collection.insert_one(data)
        return jsonify({'success': True, 'message': 'Registration successful'})

    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/contact')
def contact():
    return render_template("contactus.html") 


@app.route('/submit_contact', methods=['POST'])
@csrf.exempt
def submit_contact():
    try:
        # Get form data
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        rollno = request.form.get("rollno", "").strip()
        subject = request.form.get("subject", "").strip()
        message = request.form.get("message", "").strip()

        # Input validation
        if not all([name, email, subject, message]):
            return jsonify({"message": "All required fields must be filled"}), 400

        if not re.match(r'^[\w\.-]+@[\w\.-]+\.\w+$', email):
            return jsonify({"message": "Invalid email format"}), 400

        if len(message) > 5000:
            return jsonify({"message": "Message too long (max 5000 characters)"}), 400

        # Insert into MongoDB
        contact_data = {
            "name": name,
            "email": email,
            "rollno": rollno,
            "subject": subject,
            "message": message,
            "submitted_at": datetime.now()
        }

        feedback_collection.insert_one(contact_data)

        return jsonify({"message": "Your message has been received. Thank you!"}), 200

    except Exception as e:
        return jsonify({"message": f"Error: {str(e)}"}), 500


@app.route('/profile')
def profile():
    user_email = session.get('user', '')
    return render_template('profile.html', user_email=user_email)

@app.route('/get-profile', methods=['POST'])
@csrf.exempt
def get_profile():
    data = request.get_json(silent=True) or {}
    identifier = (data.get('email') or '').strip()
    if not identifier:
        return jsonify({'error': 'Please provide an Email or Student ID.'}), 400

    identifier_lower = identifier.lower()

    student = user_collection.find_one({
        '$or': [
            {'email': identifier_lower},
            {'email': identifier},
            {'rollno': {'$regex': f'^{re.escape(identifier)}$', '$options': 'i'}}
        ]
    })

    if not student:
        return jsonify({'error': f'No student found with "{identifier}". Please check the Email or Student ID.'}), 404

    rollno = student.get('rollno', 'N/A')
    student_name = student.get('name', 'Unknown')
    student_email = student.get('email', '')

    registered_events = []
    try:
        query_conditions = []
        if rollno and rollno != 'N/A':
            query_conditions.append({'rollno': {'$regex': f'^{re.escape(rollno)}$', '$options': 'i'}})
        if student_name and student_name != 'Unknown':
            query_conditions.append({'name': {'$regex': f'^{re.escape(student_name)}$', '$options': 'i'}})
        if student_email:
            query_conditions.append({'email': student_email.lower()})

        if query_conditions:
            cursor = events_collection.find({'$or': query_conditions}).sort([('submitted_at', -1)])
            for doc in cursor:
                ev_name = doc.get('event', 'Campus Event')
                ev_date = doc.get('date', 'TBD')
                ev_submitted = doc.get('submitted_at', '')

                if isinstance(ev_date, datetime):
                    ev_date = ev_date.strftime('%d %b %Y')
                elif isinstance(ev_date, str):
                    try:
                        d_parsed = datetime.strptime(ev_date, '%Y-%m-%d')
                        ev_date = d_parsed.strftime('%d %b %Y')
                    except Exception:
                        pass

                if isinstance(ev_submitted, datetime):
                    ev_submitted = ev_submitted.strftime('%d %b %Y, %I:%M %p')

                registered_events.append({
                    'event': ev_name,
                    'date': str(ev_date),
                    'teamSize': doc.get('teamSize', 'Individual'),
                    'amountPaid': doc.get('amountPaid', 0),
                    'submitted_at': str(ev_submitted)
                })
    except Exception as err:
        print(f"Error reading registered events: {err}")

    return jsonify({
        'name': student_name,
        'student_id': rollno,
        'email': student_email,
        'department': student.get('branch', 'N/A'),
        'year': student.get('year', 'N/A'),
        'events': registered_events,
        'total_events': len(registered_events)
    })

@app.route('/participants')
def participants():
    return render_template('participantList.html')

@app.route('/api/participants')
@csrf.exempt
def get_participants():
    try:
        # Fetch all events and convert to list
        participants = list(events_collection.find({}))
        # Convert ObjectId to string for JSON serialization
        for participant in participants:
            participant['_id'] = str(participant['_id'])
        return jsonify(participants)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/about')
def about():
    return render_template('aboutus.html')

@app.route('/announcements')
def announcements():
    return render_template('announcements.html')

# Exempt blueprint JSON endpoints from CSRF
for ep in ['reset_bp.send_otp1', 'reset_bp.update_user_password']:
    view = app.view_functions.get(ep)
    if view is not None:
        csrf.exempt(view)

#############################################################################################################
if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)