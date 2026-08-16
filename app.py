import os
import sqlite3
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify, g
from werkzeug.security import generate_password_hash, check_password_hash
from flask_mail import Mail, Message
from forms import PatientLoginForm, PatientRegisterForm, DoctorLoginForm, DoctorRegisterForm, AdminLoginForm, DoctorProfileForm, ScheduleForm, DoctorForm, BookingForm
from db import get_db, close_db, init_db, DB_FILE
from datetime import datetime

# Simple config via environment
SECRET_KEY = os.environ.get('SECRET_KEY', 'dev-secret-key')
MAIL_SUPPRESS_SEND = os.environ.get('MAIL_SUPPRESS_SEND', 'true').lower() == 'true'
RAZORPAY_KEY_ID = os.environ.get('RAZORPAY_KEY_ID', 'rzp_test_your_key')
RAZORPAY_KEY_SECRET = os.environ.get('RAZORPAY_KEY_SECRET', 'rzp_test_your_secret')

def create_app():
    BASE_DIR = os.path.dirname(__file__)
    template_dir = os.path.abspath(os.path.join(BASE_DIR, 'templates'))
    static_dir = os.path.abspath(os.path.join(BASE_DIR, 'static'))
    app = Flask(__name__, template_folder=template_dir, static_folder=static_dir)
    # Ensure Jinja searches the absolute templates path
    try:
        if getattr(app, 'jinja_loader', None) and hasattr(app.jinja_loader, 'searchpath'):
            app.jinja_loader.searchpath.insert(0, template_dir)
        else:
            # fallback: set loader to FileSystemLoader
            from jinja2 import FileSystemLoader
            app.jinja_loader = FileSystemLoader([template_dir])
    except Exception:
        pass
    app.config['SECRET_KEY'] = SECRET_KEY
    app.config['MAIL_SUPPRESS_SEND'] = MAIL_SUPPRESS_SEND
    # Disable CSRF for local testing to avoid token issues. Remove or set True in production.
    app.config['WTF_CSRF_ENABLED'] = False

    mail = Mail(app)

    # DB lifecycle
    @app.teardown_appcontext
    def teardown_db(exception):
        close_db()

    # Initialize DB if needed
    init_db(app)

    # Helpers
    def query_db(query, args=(), one=False):
        cur = get_db().execute(query, args)
        rv = cur.fetchall()
        cur.close()
        return (rv[0] if rv else None) if one else rv

    def execute_db(query, args=()):
        db = get_db()
        cur = db.execute(query, args)
        db.commit()
        return cur.lastrowid

    def login_required(f):
        from functools import wraps
        @wraps(f)
        def wrapper(*args, **kwargs):
            if 'user_id' not in session:
                return redirect(url_for('login'))
            return f(*args, **kwargs)
        return wrapper

    def role_required(role):
        from functools import wraps
        def decorator(f):
            @wraps(f)
            def wrapper(*args, **kwargs):
                if 'user_id' not in session:
                    return redirect(url_for('login'))
                if session.get('role') != role:
                    flash('Access denied', 'danger')
                    return redirect(url_for('index'))
                return f(*args, **kwargs)
            return wrapper
        return decorator

    @app.context_processor
    def inject_user():
        if 'user_id' in session:
            user = query_db('SELECT id, name, email, role FROM users WHERE id = ?', (session['user_id'],), one=True)
            context = {'current_user_obj': user}
            
            if user and user['role'] == 'patient':
                # Get upcoming appointments
                upcoming = query_db('''
                    SELECT a.*, d.name as doctor_name, d.specialization 
                    FROM appointments a 
                    JOIN doctors d ON a.doctor_id = d.id 
                    WHERE a.user_id = ? AND a.date >= date("now") 
                    ORDER BY a.date ASC LIMIT 2
                ''', [user['id']])
                
                # Get recent medical records
                records = query_db('''
                    SELECT h.*, d.name as doctor_name, d.specialization 
                    FROM healthrecords h 
                    JOIN doctors d ON h.doctor_id = d.id 
                    WHERE h.user_id = ? 
                    ORDER BY h.created_at DESC LIMIT 2
                ''', [user['id']])
                
                context.update({
                    'user_upcoming_appointments': upcoming,
                    'user_medical_records': records
                })
            
            return context
        return dict(current_user_obj=None)

    # Routes
    @app.route('/')
    def index():
        specialization = request.args.get('specialization', '').strip()
        if specialization:
            doctors = query_db('SELECT * FROM doctors WHERE specialization = ?', (specialization,))
        else:
            doctors = query_db('SELECT * FROM doctors')

        # Get unique specializations for sidebar
        specializations = query_db('SELECT DISTINCT specialization FROM doctors ORDER BY specialization')
        return render_template('index.html', doctors=doctors, specializations=specializations, selected_specialization=specialization)

    @app.route('/patient/register', methods=['GET','POST'])
    def patient_register():
        form = PatientRegisterForm()
        if form.validate_on_submit():
            exists = query_db('SELECT id FROM users WHERE email = ?', (form.email.data,), one=True)
            if exists:
                flash('Email already registered', 'warning')
                return redirect(url_for('patient_register'))

            password_hash = generate_password_hash(form.password.data)
            execute_db('INSERT INTO users (name, email, password, role, age, gender, phone) VALUES (?, ?, ?, ?, ?, ?, ?)',
                       (form.name.data, form.email.data, password_hash, 'patient', form.age.data, form.gender.data, form.phone.data))
            flash('Registered as patient — please login', 'success')
            return redirect(url_for('patient_login'))

        if request.method == 'POST' and not form.validate_on_submit():
            print('Patient register form errors:', form.errors)
            flash('Registration validation failed: ' + '; '.join([f"{k}: {v[0]}" for k,v in form.errors.items()]), 'danger')

        return render_template('patient_register.html', form=form)

    @app.route('/doctor/register', methods=['GET','POST'])
    def doctor_register():
        form = DoctorRegisterForm()
        if form.validate_on_submit():
            exists = query_db('SELECT id FROM users WHERE email = ?', (form.email.data,), one=True)
            if exists:
                flash('Email already registered', 'warning')
                return redirect(url_for('doctor_register'))

            password_hash = generate_password_hash(form.password.data)
            # DoctorRegisterForm doesn't collect age/gender/phone (those are patient-only fields)
            user_id = execute_db('INSERT INTO users (name, email, password, role, age, gender, phone) VALUES (?, ?, ?, ?, ?, ?, ?)',
                                 (form.name.data, form.email.data, password_hash, 'doctor', None, None, form.contact_phone.data))

            execute_db('INSERT INTO doctors (user_id, name, specialization, qualification, years_experience, consultation_type, consultation_fee, available_days, contact_email, contact_phone, bio) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)',
                       (user_id, form.name.data, 'General', form.qualification.data, form.years_experience.data, form.consultation_type.data, form.consultation_fee.data, form.available_days.data, form.contact_email.data, form.contact_phone.data, form.bio.data))

            flash('Registered as doctor — please login', 'success')
            return redirect(url_for('doctor_login'))

        if request.method == 'POST' and not form.validate_on_submit():
            print('Doctor register form errors:', form.errors)
            flash('Registration validation failed: ' + '; '.join([f"{k}: {v[0]}" for k,v in form.errors.items()]), 'danger')

        return render_template('doctor_register.html', form=form)

    @app.route('/register', methods=['GET','POST'])
    def register():
        # No generic self-registration anymore; send visitors to the patient flow by default.
        return redirect(url_for('patient_register'))

    @app.route('/patient/login', methods=['GET','POST'])
    def patient_login():
        form = PatientLoginForm()
        if form.validate_on_submit():
            user = query_db('SELECT * FROM users WHERE email = ? AND role = ?', (form.email.data, 'patient'), one=True)
            if user and check_password_hash(user['password'], form.password.data):
                session['user_id'] = user['id']
                session['role'] = user['role']
                flash('Logged in as patient', 'success')
                return redirect(url_for('index'))
            flash('Invalid credentials', 'danger')
        else:
            if request.method == 'POST':
                print('Patient login form errors:', form.errors)
                flash('Login validation failed: ' + '; '.join([f"{k}: {v[0]}" for k,v in form.errors.items()]), 'danger')
        return render_template('patient_login.html', form=form)

    @app.route('/doctor/login', methods=['GET','POST'])
    def doctor_login():
        form = DoctorLoginForm()
        if form.validate_on_submit():
            user = query_db('SELECT * FROM users WHERE email = ? AND role = ?', (form.email.data, 'doctor'), one=True)
            if user and check_password_hash(user['password'], form.password.data):
                session['user_id'] = user['id']
                session['role'] = user['role']
                flash('Logged in as doctor', 'success')
                return redirect(url_for('index'))
            flash('Invalid credentials', 'danger')
        else:
            if request.method == 'POST':
                print('Doctor login form errors:', form.errors)
                flash('Login validation failed: ' + '; '.join([f"{k}: {v[0]}" for k,v in form.errors.items()]), 'danger')
        return render_template('doctor_login.html', form=form)

    @app.route('/login', methods=['GET','POST'])
    def login():
        # This is now the admin login (patients/doctors use their own login pages).
        form = AdminLoginForm()
        if form.validate_on_submit():
            user = query_db('SELECT * FROM users WHERE email = ? AND role = ?', (form.email.data, 'admin'), one=True)
            if user and check_password_hash(user['password'], form.password.data):
                session['user_id'] = user['id']
                session['role'] = user['role']
                flash('Logged in as admin', 'success')
                return redirect(url_for('admin_doctors'))
            flash('Invalid credentials', 'danger')
        return render_template('login.html', form=form)

    @app.route('/logout')
    def logout():
        session.clear()
        return redirect(url_for('index'))

    # Admin doctor CRUD
    @app.route('/admin/doctors')
    @login_required
    @role_required('admin')
    def admin_doctors():
        doctors = query_db('SELECT * FROM doctors')
        return render_template('admin_doctors.html', doctors=doctors)

    @app.route('/admin/doctors/add', methods=['GET','POST'])
    @login_required
    @role_required('admin')
    def add_doctor():
        form = DoctorForm()
        if form.validate_on_submit():
            execute_db('INSERT INTO doctors (name, specialization, slots_available, description, image_url) VALUES (?, ?, ?, ?, ?)',
                       (form.name.data, form.specialization.data, form.slots_available.data, form.description.data, form.image_url.data))
            flash('Doctor added', 'success')
            return redirect(url_for('admin_doctors'))
        return render_template('add_doctor.html', form=form)

    @app.route('/admin/doctors/edit/<int:doctor_id>', methods=['GET','POST'])
    @login_required
    @role_required('admin')
    def edit_doctor(doctor_id):
        d = query_db('SELECT * FROM doctors WHERE id = ?', (doctor_id,), one=True)
        if not d:
            flash('Doctor not found', 'danger')
            return redirect(url_for('admin_doctors'))
        form = DoctorForm()
        if form.validate_on_submit():
            execute_db('UPDATE doctors SET name = ?, specialization = ?, slots_available = ?, description = ?, image_url = ? WHERE id = ?',
                       (form.name.data, form.specialization.data, form.slots_available.data, form.description.data, form.image_url.data, doctor_id))
            flash('Doctor updated', 'success')
            return redirect(url_for('admin_doctors'))
        form.name.data = d['name']
        form.specialization.data = d['specialization']
        form.slots_available.data = d['slots_available']
        form.description.data = d['description']
        form.image_url.data = d['image_url']
        return render_template('add_doctor.html', form=form, edit=True)

    @app.route('/admin/doctors/delete/<int:doctor_id>', methods=['POST'])
    @login_required
    @role_required('admin')
    def delete_doctor(doctor_id):
        execute_db('DELETE FROM doctors WHERE id = ?', (doctor_id,))
        flash('Doctor deleted', 'success')
        return redirect(url_for('admin_doctors'))

    @app.route('/admin/users')
    @login_required
    @role_required('admin')
    def admin_users():
        users = query_db('SELECT * FROM users ORDER BY role, name')
        return render_template('admin_users.html', users=users)

    @app.route('/admin/users/<int:user_id>', methods=['DELETE'])
    @login_required
    @role_required('admin')
    def delete_user(user_id):
        user = query_db('SELECT * FROM users WHERE id = ?', (user_id,), one=True)
        if not user:
            return jsonify({'success': False, 'error': 'User not found'}), 404
        if user['role'] == 'admin':
            return jsonify({'success': False, 'error': 'Cannot delete an admin account'}), 400
        if user['role'] == 'doctor':
            execute_db('DELETE FROM doctors WHERE user_id = ?', (user_id,))
        execute_db('DELETE FROM users WHERE id = ?', (user_id,))
        return jsonify({'success': True})

    @app.route('/admin/appointments')
    @login_required
    @role_required('admin')
    def admin_appointments():
        appointments = query_db('''
            SELECT a.*, d.name as doctor_name, u.name as patient_name
            FROM appointments a
            JOIN doctors d ON a.doctor_id = d.id
            JOIN users u ON a.user_id = u.id
            ORDER BY a.date DESC, a.time DESC
        ''')
        return render_template('admin_appointments.html', appointments=appointments)

    @app.route('/admin/appointments/<int:appointment_id>', methods=['DELETE'])
    @login_required
    @role_required('admin')
    def delete_appointment(appointment_id):
        appt = query_db('SELECT id FROM appointments WHERE id = ?', (appointment_id,), one=True)
        if not appt:
            return jsonify({'success': False, 'error': 'Appointment not found'}), 404
        execute_db('DELETE FROM appointments WHERE id = ?', (appointment_id,))
        return jsonify({'success': True})

    @app.route('/doctor/<int:doctor_id>')
    def doctor_detail(doctor_id):
        d = query_db('SELECT * FROM doctors WHERE id = ?', (doctor_id,), one=True)
        if not d:
            flash('Doctor not found', 'danger')
            return redirect(url_for('index'))
        # Provide a BookingForm to the template so logged-in users can book via the inline form
        form = BookingForm()
        return render_template('doctor_detail.html', doctor=d, form=form)

    @app.route('/search', methods=['GET', 'POST'])
    def search():
        if request.method == 'POST':
            # Handle the new search form from homepage
            hospital = request.form.get('hospital', '').strip()
            checkin = request.form.get('checkin', '').strip()
            checkout = request.form.get('checkout', '').strip()
            patients = request.form.get('patients', '').strip()
            booking_for_other = request.form.get('bookingForOther') == 'on'

            # For now, redirect to search with hospital as query
            # In a full implementation, this would filter hospitals/doctors by these criteria
            return redirect(url_for('search', q=hospital))

        q = request.args.get('q','').strip()
        specialization = request.args.get('specialization','').strip()
        doctors = []
        if q or specialization:
            qlike = f'%{q}%' if q else '%'
            spec_like = f'%{specialization}%' if specialization else '%'
            if q and specialization:
                doctors = query_db('SELECT * FROM doctors WHERE (name LIKE ? OR specialization LIKE ?) AND specialization LIKE ?', (qlike, qlike, spec_like))
            elif q:
                doctors = query_db('SELECT * FROM doctors WHERE name LIKE ? OR specialization LIKE ?', (qlike, qlike))
            elif specialization:
                doctors = query_db('SELECT * FROM doctors WHERE specialization LIKE ?', (spec_like,))
        return render_template('search.html', doctors=doctors, q=q, specialization=specialization)

    @app.route('/slots')
    def slots():
        doctor_id = request.args.get('doctor_id', type=int)
        date_str = request.args.get('date')
        if not doctor_id or not date_str:
            return jsonify({'slots': []})
        d = query_db('SELECT slots_available FROM doctors WHERE id = ?', (doctor_id,), one=True)
        if not d or not d['slots_available']:
            return jsonify({'slots': []})
        all_slots = [s.strip() for s in d['slots_available'].split(',') if s.strip()]
        booked = query_db('SELECT time FROM appointments WHERE doctor_id = ? AND date = ?', (doctor_id, date_str))
        booked_times = [b['time'] for b in booked]
        available = [s for s in all_slots if s not in booked_times]
        return jsonify({'slots': available})

    @app.route('/avatar/<int:doctor_id>.svg')
    def avatar(doctor_id):
        """Return a simple SVG avatar for a doctor (initials + gradient)."""
        d = query_db('SELECT name FROM doctors WHERE id = ?', (doctor_id,), one=True)
        if not d:
            initials = 'DR'
        else:
            parts = d['name'].split()
            initials = ''.join([p[0] for p in parts[:2]]).upper()
        # choose a gradient based on id
        g1 = (50 + (doctor_id * 37) % 150)
        g2 = (120 + (doctor_id * 53) % 120)
        svg = f'''<svg xmlns="http://www.w3.org/2000/svg" width="600" height="450" viewBox="0 0 600 450">
<defs>
    <linearGradient id="g{doctor_id}" x1="0" x2="1">
        <stop offset="0" stop-color="hsl({g1},70%,85%)" />
        <stop offset="1" stop-color="hsl({g2},70%,92%)" />
    </linearGradient>
</defs>
<rect width="100%" height="100%" fill="url(#g{doctor_id})"/>
<text x="50%" y="50%" dominant-baseline="middle" text-anchor="middle" font-family="Arial, Helvetica, sans-serif" font-size="96" fill="#374151" opacity="0.95">{initials}</text>
</svg>'''
        return app.response_class(svg, mimetype='image/svg+xml')

    @app.route('/book/<int:doctor_id>', methods=['GET','POST'])
    @login_required
    def book(doctor_id):
        form = BookingForm()
        d = query_db('SELECT * FROM doctors WHERE id = ?', (doctor_id,), one=True)
        if form.validate_on_submit():
            # check double booking
            exists = query_db('SELECT id FROM appointments WHERE doctor_id = ? AND date = ? AND time = ?',
                              (doctor_id, form.date.data.strftime('%Y-%m-%d'), form.time.data), one=True)
            if exists:
                flash('Slot already booked', 'warning')
                return redirect(url_for('book', doctor_id=doctor_id))
            execute_db('INSERT INTO appointments (doctor_id, user_id, date, time) VALUES (?, ?, ?, ?)',
                       (doctor_id, session['user_id'], form.date.data.strftime('%Y-%m-%d'), form.time.data))
            # send email (console by default)
            try:
                user = query_db('SELECT email FROM users WHERE id = ?', (session['user_id'],), one=True)
                msg = Message('Appointment Confirmation', recipients=[user['email']])
                msg.body = f"Your appointment with {d['name']} on {form.date.data} at {form.time.data} is confirmed."
                mail.send(msg)
            except Exception as e:
                print('Mail send failed/suppressed:', e)
            flash('Appointment booked. Proceed to payment if required.', 'success')
            return redirect(url_for('dashboard'))
        return render_template('book.html', doctor=d, form=form)

    @app.route('/dashboard')
    @login_required
    def dashboard():
        if session.get('role') == 'doctor':
            return redirect(url_for('doctor_dashboard'))
        # Patient dashboard
        from datetime import date
        today = date.today().isoformat()
        upcoming_appts = query_db('SELECT a.*, d.name as doctor_name, d.specialization FROM appointments a JOIN doctors d ON a.doctor_id = d.id WHERE a.user_id = ? AND a.date >= ? ORDER BY a.date ASC', (session['user_id'], today))
        past_appts = query_db('SELECT a.*, d.name as doctor_name, d.specialization, h.notes, h.prescription FROM appointments a JOIN doctors d ON a.doctor_id = d.id LEFT JOIN healthrecords h ON a.id = h.appointment_id WHERE a.user_id = ? AND a.date < ? ORDER BY a.date DESC', (session['user_id'], today))
        return render_template('dashboard.html', upcoming_appointments=upcoming_appts, past_appointments=past_appts)

    @app.route('/pay/<int:appointment_id>', methods=['GET','POST'])
    @login_required
    def pay(appointment_id):
        appt = query_db('SELECT a.*, d.name as doctor_name FROM appointments a JOIN doctors d ON a.doctor_id = d.id WHERE a.id = ?', (appointment_id,), one=True)
        if request.method == 'POST':
            execute_db('UPDATE appointments SET payment_status = ? WHERE id = ?', ('paid', appointment_id))
            flash('Payment recorded (test)', 'success')
            return redirect(url_for('dashboard'))
        return render_template('payment.html', appointment=appt)

    @app.route('/feedback')
    def feedback():
        """Simple feedback page showing dummy hospital feedback entries.
        This uses in-memory dummy data for demonstration.
        """
        feedbacks = [
            {'name': 'John Doe', 'rating': 5, 'comment': 'Excellent care and quick appointments.', 'date': '2025-10-28'},
            {'name': 'Jane Smith', 'rating': 4, 'comment': 'Friendly staff and neat facilities.', 'date': '2025-10-30'},
            {'name': 'Ali Khan', 'rating': 5, 'comment': 'Doctor was attentive and helpful.', 'date': '2025-11-01'},
            {'name': 'Maria Garcia', 'rating': 3, 'comment': 'Wait time was a bit long but treatment was good.', 'date': '2025-11-03'},
        ]
        return render_template('feedback.html', feedbacks=feedbacks)

    # Doctor routes
    @app.route('/doctor/dashboard')
    @login_required
    @role_required('doctor')
    def doctor_dashboard():
        doctor = query_db('SELECT * FROM doctors WHERE user_id = ?', (session['user_id'],), one=True)
        if not doctor:
            flash('Doctor profile not found', 'danger')
            return redirect(url_for('index'))
        # Get today's appointments
        from datetime import date
        today = date.today().isoformat()
        today_appts = query_db('SELECT a.*, u.name as patient_name, u.email as patient_email FROM appointments a JOIN users u ON a.user_id = u.id WHERE a.doctor_id = ? AND a.date = ? ORDER BY a.time ASC', (doctor['id'], today))
        # Get upcoming appointments
        upcoming_appts = query_db('SELECT a.*, u.name as patient_name, u.email as patient_email FROM appointments a JOIN users u ON a.user_id = u.id WHERE a.doctor_id = ? AND a.date > ? ORDER BY a.date ASC, a.time ASC LIMIT 5', (doctor['id'], today))

        # Check if doctor's email ends with '@hospital.com'
        user = query_db('SELECT email FROM users WHERE id = ?', (session['user_id'],), one=True)
        is_hospital_doctor = user and user['email'].endswith('@hospital.com')

        doctor_registration = None
        patient_departments = None
        if is_hospital_doctor:
            # Get full doctor registration details
            doctor_registration = doctor
            # Get patient details grouped by department (specialization)
            patient_departments = query_db('''
                SELECT d.specialization as department, COUNT(DISTINCT u.id) as patient_count, GROUP_CONCAT(DISTINCT u.name) as patient_names
                FROM appointments a
                JOIN users u ON a.user_id = u.id
                JOIN doctors d ON a.doctor_id = d.id
                WHERE a.doctor_id = ?
                GROUP BY d.specialization
                ORDER BY d.specialization
            ''', (doctor['id'],))

        return render_template('doctor_dashboard.html', doctor=doctor, today_appointments=today_appts, upcoming_appointments=upcoming_appts, is_hospital_doctor=is_hospital_doctor, doctor_registration=doctor_registration, patient_departments=patient_departments)

    @app.route('/doctor/profile', methods=['GET','POST'])
    @login_required
    @role_required('doctor')
    def doctor_profile():
        doctor = query_db('SELECT * FROM doctors WHERE user_id = ?', (session['user_id'],), one=True)
        if not doctor:
            flash('Doctor profile not found', 'danger')
            return redirect(url_for('doctor_dashboard'))
        form = DoctorProfileForm()
        if form.validate_on_submit():
            execute_db('UPDATE doctors SET specialization = ?, qualification = ?, years_experience = ?, consultation_type = ?, consultation_fee = ?, available_days = ?, contact_email = ?, contact_phone = ?, bio = ? WHERE id = ?',
                       (form.specialization.data, form.qualification.data, form.years_experience.data, form.consultation_type.data, form.consultation_fee.data, form.available_days.data, form.contact_email.data, form.contact_phone.data, form.bio.data, doctor['id']))
            flash('Profile updated', 'success')
            return redirect(url_for('doctor_profile'))
        form.specialization.data = doctor['specialization']
        form.qualification.data = doctor['qualification']
        form.years_experience.data = doctor['years_experience']
        form.consultation_type.data = doctor['consultation_type']
        form.consultation_fee.data = doctor['consultation_fee']
        form.available_days.data = doctor['available_days']
        form.contact_email.data = doctor['contact_email']
        form.contact_phone.data = doctor['contact_phone']
        form.bio.data = doctor['bio']
        return render_template('doctor_profile.html', form=form, doctor=doctor)

    @app.route('/doctor/appointments')
    @login_required
    @role_required('doctor')
    def doctor_appointments():
        doctor = query_db('SELECT * FROM doctors WHERE user_id = ?', (session['user_id'],), one=True)
        if not doctor:
            flash('Doctor profile not found', 'danger')
            return redirect(url_for('doctor_dashboard'))
        from datetime import date
        today = date.today().isoformat()
        all_appts = query_db('SELECT a.*, u.name as patient_name, u.email as patient_email FROM appointments a JOIN users u ON a.user_id = u.id WHERE a.doctor_id = ? ORDER BY a.date DESC, a.time DESC', (doctor['id'],))
        return render_template('doctor_appointments.html', appointments=all_appts, doctor=doctor)

    @app.route('/doctor/appointments/<int:appointment_id>/accept', methods=['POST'])
    @login_required
    @role_required('doctor')
    def accept_appointment(appointment_id):
        doctor = query_db('SELECT id FROM doctors WHERE user_id = ?', (session['user_id'],), one=True)
        if not doctor:
            flash('Doctor profile not found', 'danger')
            return redirect(url_for('doctor_dashboard'))
        appt = query_db('SELECT * FROM appointments WHERE id = ? AND doctor_id = ?', (appointment_id, doctor['id']), one=True)
        if not appt:
            flash('Appointment not found', 'danger')
            return redirect(url_for('doctor_appointments'))
        execute_db('UPDATE appointments SET status = ? WHERE id = ?', ('confirmed', appointment_id))
        flash('Appointment accepted', 'success')
        return redirect(url_for('doctor_appointments'))

    @app.route('/doctor/appointments/<int:appointment_id>/cancel', methods=['POST'])
    @login_required
    @role_required('doctor')
    def cancel_appointment(appointment_id):
        doctor = query_db('SELECT id FROM doctors WHERE user_id = ?', (session['user_id'],), one=True)
        if not doctor:
            flash('Doctor profile not found', 'danger')
            return redirect(url_for('doctor_dashboard'))
        appt = query_db('SELECT * FROM appointments WHERE id = ? AND doctor_id = ?', (appointment_id, doctor['id']), one=True)
        if not appt:
            flash('Appointment not found', 'danger')
            return redirect(url_for('doctor_appointments'))
        execute_db('UPDATE appointments SET status = ? WHERE id = ?', ('cancelled', appointment_id))
        flash('Appointment cancelled', 'success')
        return redirect(url_for('doctor_appointments'))

    @app.route('/doctor/patients')
    @login_required
    @role_required('doctor')
    def doctor_patients():
        doctor = query_db('SELECT * FROM doctors WHERE user_id = ?', (session['user_id'],), one=True)
        if not doctor:
            flash('Doctor profile not found', 'danger')
            return redirect(url_for('doctor_dashboard'))
        patients = query_db('SELECT DISTINCT u.*, COUNT(a.id) as appointment_count FROM users u JOIN appointments a ON u.id = a.user_id WHERE a.doctor_id = ? GROUP BY u.id ORDER BY u.name', (doctor['id'],))
        return render_template('doctor_patients.html', patients=patients, doctor=doctor)

    @app.route('/doctor/schedule', methods=['GET','POST'])
    @login_required
    @role_required('doctor')
    def doctor_schedule():
        doctor = query_db('SELECT * FROM doctors WHERE user_id = ?', (session['user_id'],), one=True)
        if not doctor:
            flash('Doctor profile not found', 'danger')
            return redirect(url_for('doctor_dashboard'))
        form = ScheduleForm()
        if form.validate_on_submit():
            execute_db('UPDATE doctors SET available_days = ?, slots_available = ? WHERE id = ?', (form.available_days.data, form.slots_available.data, doctor['id']))
            flash('Schedule updated', 'success')
            return redirect(url_for('doctor_schedule'))
        form.available_days.data = doctor['available_days']
        form.slots_available.data = doctor['slots_available']
        return render_template('doctor_schedule.html', form=form, doctor=doctor)

    return app

if __name__ == '__main__':
    app = create_app()
    # Debugging: print template folder and available templates to help diagnose TemplateNotFound
    try:
        print('Flask template_folder:', app.template_folder)
        print('Absolute path exists:', os.path.exists(app.template_folder))
        print('Templates in folder:', os.listdir(app.template_folder))
        loader = getattr(app, 'jinja_loader', None)
        if loader and hasattr(loader, 'searchpath'):
            print('Jinja loader searchpath:', loader.searchpath)
    except Exception as e:
        print('Debug print failed:', e)

    app.run(debug=True, port=8000)
