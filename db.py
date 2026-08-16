import sqlite3
from flask import current_app, g
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'instance')
DB_FILE = os.path.join(DB_PATH, 'site.db')

def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        os.makedirs(DB_PATH, exist_ok=True)
        db = g._database = sqlite3.connect(DB_FILE, detect_types=sqlite3.PARSE_DECLTYPES)
        db.row_factory = sqlite3.Row
    return db

def close_db(e=None):
    db = g.pop('_database', None)
    if db is not None:
        db.close()

def init_db(app):
    """Create tables if they don't exist and seed basic data."""
    schema = '''
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'patient',
        age INTEGER,
        gender TEXT,
        phone TEXT
    );

    CREATE TABLE IF NOT EXISTS hospitals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        address TEXT NOT NULL,
        phone TEXT NOT NULL,
        location TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS doctors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        name TEXT NOT NULL,
        specialization TEXT,
        slots_available TEXT,
        description TEXT,
        image_url TEXT,
        hospital_id INTEGER,
        qualification TEXT,
        years_experience INTEGER,
        consultation_type TEXT,
        consultation_fee REAL,
        available_days TEXT,
        contact_email TEXT,
        contact_phone TEXT,
        bio TEXT,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(hospital_id) REFERENCES hospitals(id)
    );

    CREATE TABLE IF NOT EXISTS appointments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        doctor_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        time TEXT NOT NULL,
        status TEXT DEFAULT 'booked',
        payment_status TEXT DEFAULT 'pending',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(doctor_id) REFERENCES doctors(id),
        FOREIGN KEY(user_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS healthrecords (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        doctor_id INTEGER NOT NULL,
        notes TEXT,
        prescription TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY(user_id) REFERENCES users(id),
        FOREIGN KEY(doctor_id) REFERENCES doctors(id)
    );
    '''
    with app.app_context():
        db = get_db()
        db.executescript(schema)
        db.commit()

        # seed admin and sample doctors if not present
        cur = db.execute("SELECT id FROM users WHERE email = ?", ('admin@example.com',))
        if cur.fetchone() is None:
            from werkzeug.security import generate_password_hash
            db.execute("INSERT INTO users (name, email, password, role) VALUES (?, ?, ?, ?)",
                       ('Admin', 'admin@example.com', generate_password_hash('adminpass'), 'admin'))
            db.commit()

        # Add test hospital doctor
        cur = db.execute("SELECT id FROM users WHERE email = ?", ('doctor@hospital.com',))
        if cur.fetchone() is None:
            from werkzeug.security import generate_password_hash
            user_id = db.execute("INSERT INTO users (name, email, password, role, age, gender, phone) VALUES (?, ?, ?, ?, ?, ?, ?)",
                                 ('Hospital Doctor', 'doctor@hospital.com', generate_password_hash('password'), 'doctor', 35, 'Male', '+91-9876543210')).lastrowid
            db.execute("INSERT INTO doctors (user_id, name, specialization, qualification, years_experience, consultation_type, consultation_fee, available_days, contact_email, contact_phone, bio) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       (user_id, 'Hospital Doctor', 'Cardiology', 'MD Cardiology', 10, 'In-person', 1500, 'Mon-Fri', 'doctor@hospital.com', '+91-9876543210', 'Experienced cardiologist at City Care Hospital.'))
            db.commit()

        # Add hospitals if none exist
        cur = db.execute("SELECT COUNT(1) AS cnt FROM hospitals")
        if cur.fetchone()['cnt'] == 0:
            hospitals = [
                ('City Care Hospital', '123 MG Road, Bangalore - 560001', '+91-80-12345678', 'Bangalore Central'),
                ('LifeLine Medical Center', '45 Anna Salai, Chennai - 600002', '+91-44-23456789', 'Chennai T Nagar'),
                ('Medicare Plus Hospital', '789 Linking Road, Mumbai - 400054', '+91-22-34567890', 'Mumbai Bandra'),
                ('Unity Healthcare', '56 Jubilee Hills, Hyderabad - 500033', '+91-40-45678901', 'Hyderabad Jubilee Hills'),
                ('Green Valley Medical', '234 Civil Lines, Delhi - 110054', '+91-11-56789012', 'Delhi North')
            ]
            for name, address, phone, location in hospitals:
                db.execute("INSERT INTO hospitals (name, address, phone, location) VALUES (?, ?, ?, ?)",
                           (name, address, phone, location))
            db.commit()

        # Ensure doctors table has description and image_url columns (add if missing)
        cols = [r['name'] for r in db.execute("PRAGMA table_info('doctors')").fetchall()]
        if 'description' not in cols:
            db.execute("ALTER TABLE doctors ADD COLUMN description TEXT")
        if 'image_url' not in cols:
            db.execute("ALTER TABLE doctors ADD COLUMN image_url TEXT")

        # Ensure healthrecords table has appointment_id column (add if missing)
        health_cols = [r['name'] for r in db.execute("PRAGMA table_info('healthrecords')").fetchall()]
        if 'appointment_id' not in health_cols:
            db.execute("ALTER TABLE healthrecords ADD COLUMN appointment_id INTEGER REFERENCES appointments(id)")
        db.commit()

        cur = db.execute("SELECT COUNT(1) AS cnt FROM doctors WHERE hospital_id IS NOT NULL")
        if cur.fetchone()['cnt'] == 0:
            # Standard slots from 9am to 5pm every 30 minutes
            standard_slots = '09:00,09:30,10:00,10:30,11:00,11:30,12:00,12:30,13:00,13:30,14:00,14:30,15:00,15:30,16:00,16:30'
            doctors = [
                ('Dr. Arjun Mehta', 'Cardiology', standard_slots, 'Expert in heart health and preventive cardiology.', '/static/images/Arjun mehta.jpeg', 1),
                ('Dr. Neha Reddy', 'Dermatology', standard_slots, 'Skin specialist focusing on acne and eczema.', '/static/images/neha reddy.jpeg', 1),
                ('Dr. Rohan Sharma', 'Pediatrics', standard_slots, 'Pediatrician with 10+ years experience in child wellness.', '/static/images/Rohan Sharma.jpeg', 2),
                ('Dr. Kavya Iyer', 'Orthopedics', standard_slots, 'Orthopedic surgeon specializing in sports injuries.', '/static/images/kavya iyyer.jpeg', 2),
                ('Dr. Vikram Nair', 'Gynecology', standard_slots, 'Women health and prenatal care specialist.', '/static/images/vikram nayar.jpeg', 3),
                ('Dr. Sneha Deshmukh', 'Neurology', standard_slots, 'Neurologist with focus on migraine and epilepsy.', '/static/images/sneha deshmukh.jpeg', 3),
                ('Dr. Rahul Bansal', 'ENT', standard_slots, 'ENT specialist for hearing and sinus issues.', '/static/images/rahul bansal.jpeg', 4),
                ('Dr. Priya Kulkarni', 'Ophthalmology', standard_slots, 'Eyes and vision correction specialist.', '/static/images/priya kulakarni.jpeg', 4),
                ('Dr. Aditya Rao', 'Endocrinology', standard_slots, 'Diabetes and hormonal disorders specialist.', '/static/images/aditya rao.jpeg', 5),
                ('Dr. Meera Menon', 'Urology', standard_slots, 'Urologist experienced in kidney and urinary care.', '/static/images/meea menon.jpeg', 5)
            ]
            for name, spec, slots, desc, img, hospital_id in doctors:
                db.execute("INSERT INTO doctors (name, specialization, slots_available, description, image_url, hospital_id) VALUES (?, ?, ?, ?, ?, ?)",
                           (name, spec, slots, desc, img, hospital_id))
            db.commit()

        # Update image_url for existing doctors to use static images
        image_mapping = {
            'Dr. Arjun Mehta': '/static/images/Arjun mehta.jpeg',
            'Dr. Neha Reddy': '/static/images/neha reddy.jpeg',
            'Dr. Rohan Sharma': '/static/images/Rohan Sharma.jpeg',
            'Dr. Kavya Iyer': '/static/images/kavya iyyer.jpeg',
            'Dr. Vikram Nair': '/static/images/vikram nayar.jpeg',
            'Dr. Sneha Deshmukh': '/static/images/sneha deshmukh.jpeg',
            'Dr. Rahul Bansal': '/static/images/rahul bansal.jpeg',
            'Dr. Priya Kulkarni': '/static/images/priya kulakarni.jpeg',
            'Dr. Aditya Rao': '/static/images/aditya rao.jpeg',
            'Dr. Meera Menon': '/static/images/meea menon.jpeg'
        }
        for name, img_url in image_mapping.items():
            db.execute("UPDATE doctors SET image_url = ? WHERE name = ?", (img_url, name))
        db.commit()
