"""
Hospital Management System (HMS) - SaaS Platform
Multi-tenant, RBAC-enabled hospital management application
"""

import os
import json
from datetime import datetime, date, timedelta
from functools import wraps

from flask import (Flask, render_template, redirect, url_for, flash,
                   request, jsonify, abort, session)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (LoginManager, UserMixin, login_user, logout_user,
                         login_required, current_user)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from dotenv import load_dotenv
from sqlalchemy import text

# Flask-Migrate is optional — enables DB migrations but not required to run
try:
    from flask_migrate import Migrate as FlaskMigrate
    _has_migrate = True
except ImportError:
    _has_migrate = False

load_dotenv()

# ── App Factory ──────────────────────────────────────────────────────────────
app = Flask(__name__)
app.config['SECRET_KEY'] = os.environ.get('SECRET_KEY', 'dev-secret-key-2024')

# ── Database Selection ────────────────────────────────────────────────────────
# Priority:
#   1. DATABASE_URL env var — set this in .env to use PostgreSQL
#   2. SQLite fallback — zero-config, works everywhere, great for local dev
#
# To use PostgreSQL, add this to your .env:
#   DATABASE_URL=postgresql://hms_user:hms_password@localhost:5432/hms_db
# Then grant permissions in psql:
#   GRANT ALL ON SCHEMA public TO hms_user;
#   GRANT ALL PRIVILEGES ON DATABASE hms_db TO hms_user;

_db_url = os.environ.get('DATABASE_URL', '').strip()

if _db_url:
    _display = _db_url.split('@')[-1] if '@' in _db_url else _db_url
    print(f"ℹ️  Using database: {_display}")
else:
    _db_url = 'sqlite:///hms.db'
    print("ℹ️  Using SQLite (hms.db) — zero config local mode.")
    print("    To use PostgreSQL: set DATABASE_URL in .env")

app.config['SQLALCHEMY_DATABASE_URI'] = _db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024

db = SQLAlchemy(app)
if _has_migrate:
    migrate = FlaskMigrate(app, db)
login_manager = LoginManager(app)
login_manager.login_view = 'login'
login_manager.login_message_category = 'info'

# ── Role Constants ────────────────────────────────────────────────────────────
ROLES = {
    'admin': 'Admin',
    'doctor': 'Doctor',
    'nurse': 'Nurse',
    'receptionist': 'Receptionist',
    'facilitator': 'Facilitator',
    'it_support': 'IT Support'
}

ROLE_PERMISSIONS = {
    'admin': ['all'],
    'doctor': ['view_patients', 'edit_records', 'view_appointments',
               'manage_appointments', 'view_billing', 'create_prescriptions'],
    'nurse': ['view_patients', 'view_appointments', 'edit_vitals',
              'view_records', 'create_notes'],
    'receptionist': ['register_patients', 'book_appointments',
                     'view_patients', 'view_appointments', 'process_billing'],
    'facilitator': ['view_reports', 'view_patients', 'view_appointments',
                    'manage_resources'],
    'it_support': ['view_system', 'manage_users']
}

# ── Models ────────────────────────────────────────────────────────────────────
class Hospital(db.Model):
    __tablename__ = 'hospitals'
    id = db.Column(db.Integer, primary_key=True)
    hospital_id = db.Column(db.String(20), unique=True, nullable=False)  # e.g. HMS-001
    name = db.Column(db.String(200), nullable=False)
    address = db.Column(db.Text)
    city = db.Column(db.String(100))
    state = db.Column(db.String(100))
    country = db.Column(db.String(100), default='India')
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120), unique=True)
    website = db.Column(db.String(200))
    logo_url = db.Column(db.String(300))
    subscription_plan = db.Column(db.String(50), default='basic')  # basic/pro/enterprise
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    users = db.relationship('User', backref='hospital', lazy=True)
    patients = db.relationship('Patient', backref='hospital', lazy=True)
    appointments = db.relationship('Appointment', backref='hospital', lazy=True)

    def __repr__(self):
        return f'<Hospital {self.hospital_id}: {self.name}>'


class User(UserMixin, db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    employee_id = db.Column(db.String(20), unique=True)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospitals.id'), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(50), nullable=False, default='receptionist')
    specialization = db.Column(db.String(100))  # for doctors
    department = db.Column(db.String(100))
    phone = db.Column(db.String(20))
    avatar_url = db.Column(db.String(300))
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)

    appointments = db.relationship('Appointment', backref='doctor',
                                   foreign_keys='Appointment.doctor_id', lazy=True)
    medical_records = db.relationship('MedicalRecord', backref='doctor',
                                      foreign_keys='MedicalRecord.doctor_id', lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def has_permission(self, perm):
        perms = ROLE_PERMISSIONS.get(self.role, [])
        return 'all' in perms or perm in perms

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def display_role(self):
        return ROLES.get(self.role, self.role)

    def __repr__(self):
        return f'<User {self.employee_id}: {self.full_name}>'


class Patient(db.Model):
    __tablename__ = 'patients'
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.String(20), nullable=False)  # hospital-scoped unique ID
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospitals.id'), nullable=False)
    first_name = db.Column(db.String(100), nullable=False)
    last_name = db.Column(db.String(100), nullable=False)
    dob = db.Column(db.Date)
    gender = db.Column(db.String(10))
    blood_group = db.Column(db.String(5))
    phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.Text)
    city = db.Column(db.String(100))
    emergency_contact_name = db.Column(db.String(100))
    emergency_contact_phone = db.Column(db.String(20))
    insurance_provider = db.Column(db.String(100))
    insurance_id = db.Column(db.String(50))
    allergies = db.Column(db.Text)
    chronic_conditions = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True)
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    registered_by = db.Column(db.Integer, db.ForeignKey('users.id'))

    appointments = db.relationship('Appointment', backref='patient', lazy=True)
    medical_records = db.relationship('MedicalRecord', backref='patient', lazy=True)
    bills = db.relationship('Bill', backref='patient', lazy=True)

    __table_args__ = (db.UniqueConstraint('patient_id', 'hospital_id'),)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    @property
    def age(self):
        if self.dob:
            today = date.today()
            return today.year - self.dob.year - (
                (today.month, today.day) < (self.dob.month, self.dob.day))
        return None

    def __repr__(self):
        return f'<Patient {self.patient_id}: {self.full_name}>'


class Appointment(db.Model):
    __tablename__ = 'appointments'
    id = db.Column(db.Integer, primary_key=True)
    appointment_id = db.Column(db.String(20), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospitals.id'), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    appointment_date = db.Column(db.Date, nullable=False)
    appointment_time = db.Column(db.Time, nullable=False)
    appointment_type = db.Column(db.String(50), default='consultation')
    status = db.Column(db.String(30), default='scheduled')
    reason = db.Column(db.Text)
    notes = db.Column(db.Text)
    department = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))

    __table_args__ = (db.UniqueConstraint('appointment_id', 'hospital_id'),)


class MedicalRecord(db.Model):
    __tablename__ = 'medical_records'
    id = db.Column(db.Integer, primary_key=True)
    record_id = db.Column(db.String(20), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospitals.id'), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    doctor_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.id'))
    visit_date = db.Column(db.Date, nullable=False, default=date.today)
    chief_complaint = db.Column(db.Text)
    diagnosis = db.Column(db.Text)
    treatment_plan = db.Column(db.Text)
    prescriptions = db.Column(db.Text)  # JSON string
    lab_tests = db.Column(db.Text)
    notes = db.Column(db.Text)
    bp = db.Column(db.String(20))
    pulse = db.Column(db.String(10))
    temperature = db.Column(db.String(10))
    weight = db.Column(db.String(10))
    height = db.Column(db.String(10))
    follow_up_date = db.Column(db.Date)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    __table_args__ = (db.UniqueConstraint('record_id', 'hospital_id'),)


class Bill(db.Model):
    __tablename__ = 'bills'
    id = db.Column(db.Integer, primary_key=True)
    bill_id = db.Column(db.String(20), nullable=False)
    hospital_id = db.Column(db.Integer, db.ForeignKey('hospitals.id'), nullable=False)
    patient_id = db.Column(db.Integer, db.ForeignKey('patients.id'), nullable=False)
    appointment_id = db.Column(db.Integer, db.ForeignKey('appointments.id'))
    bill_date = db.Column(db.Date, default=date.today)
    due_date = db.Column(db.Date)
    items = db.Column(db.Text)  # JSON: [{desc, qty, rate, amount}]
    subtotal = db.Column(db.Float, default=0.0)
    tax_percent = db.Column(db.Float, default=18.0)
    tax_amount = db.Column(db.Float, default=0.0)
    discount = db.Column(db.Float, default=0.0)
    total = db.Column(db.Float, default=0.0)
    amount_paid = db.Column(db.Float, default=0.0)
    payment_method = db.Column(db.String(50))
    status = db.Column(db.String(30), default='pending')  # pending/paid/partial/cancelled
    notes = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))

    __table_args__ = (db.UniqueConstraint('bill_id', 'hospital_id'),)


# ── Login Manager ─────────────────────────────────────────────────────────────
@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


# ── RBAC Decorators ───────────────────────────────────────────────────────────
def roles_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if current_user.role not in roles and 'admin' not in roles:
                flash('Access denied. Insufficient permissions.', 'danger')
                return redirect(url_for('dashboard'))
            if current_user.role not in roles:
                flash('Access denied.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


def permission_required(perm):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if not current_user.is_authenticated:
                return redirect(url_for('login'))
            if not current_user.has_permission(perm):
                flash('You do not have permission to access this resource.', 'danger')
                return redirect(url_for('dashboard'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator


# ── ID Generators ─────────────────────────────────────────────────────────────
def generate_hospital_id():
    count = Hospital.query.count() + 1
    return f"HMS-{count:04d}"


def generate_employee_id(hospital_id, role):
    prefix = {'admin': 'ADM', 'doctor': 'DOC', 'nurse': 'NRS',
               'receptionist': 'RCP', 'facilitator': 'FAC',
               'it_support': 'ITS'}.get(role, 'USR')
    count = User.query.filter_by(hospital_id=hospital_id, role=role).count() + 1
    return f"{prefix}-{hospital_id:04d}-{count:04d}"


def generate_patient_id(hospital_id):
    count = Patient.query.filter_by(hospital_id=hospital_id).count() + 1
    return f"PAT-{count:06d}"


def generate_appointment_id(hospital_id):
    count = Appointment.query.filter_by(hospital_id=hospital_id).count() + 1
    return f"APT-{count:06d}"


def generate_record_id(hospital_id):
    count = MedicalRecord.query.filter_by(hospital_id=hospital_id).count() + 1
    return f"REC-{count:06d}"


def generate_bill_id(hospital_id):
    count = Bill.query.filter_by(hospital_id=hospital_id).count() + 1
    return f"BIL-{count:06d}"


# ── Jinja2 Custom Filters ─────────────────────────────────────────────────────
@app.template_filter('enumerate')
def jinja_enumerate(iterable):
    return enumerate(iterable)

# ── Context Processor ─────────────────────────────────────────────────────────
@app.context_processor
def inject_globals():
    return {
        'ROLES': ROLES,
        'now': datetime.utcnow(),
        'app_name': 'MediCore HMS'
    }


# ═══════════════════════════════════════════════════════════════════════════════
#  AUTH ROUTES
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('landing'))


@app.route('/welcome')
def landing():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return render_template('landing.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')
        remember = bool(request.form.get('remember'))
        user = User.query.filter_by(email=email, is_active=True).first()
        if user and user.check_password(password):
            login_user(user, remember=remember)
            user.last_login = datetime.utcnow()
            db.session.commit()
            flash(f'Welcome back, {user.first_name}!', 'success')
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard'))
        flash('Invalid email or password.', 'danger')
    return render_template('auth/login.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    """Hospital admin self-registration"""
    if request.method == 'POST':
        hospital_name = request.form.get('hospital_name', '').strip()
        hospital_email = request.form.get('hospital_email', '').strip().lower()
        hospital_phone = request.form.get('hospital_phone', '').strip()
        hospital_address = request.form.get('hospital_address', '').strip()
        hospital_city = request.form.get('hospital_city', '').strip()
        hospital_state = request.form.get('hospital_state', '').strip()
        admin_first = request.form.get('admin_first', '').strip()
        admin_last = request.form.get('admin_last', '').strip()
        admin_email = request.form.get('admin_email', '').strip().lower()
        admin_phone = request.form.get('admin_phone', '').strip()
        admin_password = request.form.get('admin_password', '')
        confirm_password = request.form.get('confirm_password', '')

        if admin_password != confirm_password:
            flash('Passwords do not match.', 'danger')
            return render_template('auth/register.html')
        if len(admin_password) < 8:
            flash('Password must be at least 8 characters.', 'danger')
            return render_template('auth/register.html')
        if Hospital.query.filter_by(email=hospital_email).first():
            flash('A hospital with this email already exists.', 'danger')
            return render_template('auth/register.html')
        if User.query.filter_by(email=admin_email).first():
            flash('An account with this email already exists.', 'danger')
            return render_template('auth/register.html')

        hospital_id_str = generate_hospital_id()
        hospital = Hospital(
            hospital_id=hospital_id_str,
            name=hospital_name,
            email=hospital_email,
            phone=hospital_phone,
            address=hospital_address,
            city=hospital_city,
            state=hospital_state
        )
        db.session.add(hospital)
        db.session.flush()

        employee_id = generate_employee_id(hospital.id, 'admin')
        admin = User(
            employee_id=employee_id,
            hospital_id=hospital.id,
            first_name=admin_first,
            last_name=admin_last,
            email=admin_email,
            phone=admin_phone,
            role='admin'
        )
        admin.set_password(admin_password)
        db.session.add(admin)
        db.session.commit()

        flash(f'Hospital registered successfully! Your Hospital ID: {hospital_id_str}', 'success')
        return redirect(url_for('login'))

    return render_template('auth/register.html')


@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))


# ═══════════════════════════════════════════════════════════════════════════════
#  DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/dashboard')
@login_required
def dashboard():
    h_id = current_user.hospital_id
    today = date.today()

    stats = {
        'total_patients': Patient.query.filter_by(hospital_id=h_id, is_active=True).count(),
        'today_appointments': Appointment.query.filter_by(
            hospital_id=h_id, appointment_date=today).count(),
        'total_doctors': User.query.filter_by(hospital_id=h_id, role='doctor', is_active=True).count(),
        'pending_bills': Bill.query.filter_by(hospital_id=h_id, status='pending').count(),
        'total_staff': User.query.filter_by(hospital_id=h_id, is_active=True).count(),
        'monthly_revenue': db.session.query(
            db.func.sum(Bill.amount_paid)).filter(
            Bill.hospital_id == h_id,
            db.func.extract('month', Bill.bill_date) == today.month,
            db.func.extract('year', Bill.bill_date) == today.year
        ).scalar() or 0,
    }

    recent_appointments = Appointment.query.filter_by(
        hospital_id=h_id).order_by(
        Appointment.created_at.desc()).limit(5).all()

    recent_patients = Patient.query.filter_by(
        hospital_id=h_id).order_by(
        Patient.registered_at.desc()).limit(5).all()

    upcoming_appointments = Appointment.query.filter(
        Appointment.hospital_id == h_id,
        Appointment.appointment_date >= today,
        Appointment.status == 'scheduled'
    ).order_by(Appointment.appointment_date, Appointment.appointment_time).limit(8).all()

    # Monthly appointments for chart (last 6 months)
    monthly_data = []
    for i in range(5, -1, -1):
        month_date = today.replace(day=1) - timedelta(days=i * 30)
        count = Appointment.query.filter(
            Appointment.hospital_id == h_id,
            db.func.extract('month', Appointment.appointment_date) == month_date.month,
            db.func.extract('year', Appointment.appointment_date) == month_date.year
        ).count()
        monthly_data.append({
            'month': month_date.strftime('%b'),
            'count': count
        })

    return render_template('dashboard.html',
                           stats=stats,
                           recent_appointments=recent_appointments,
                           recent_patients=recent_patients,
                           upcoming_appointments=upcoming_appointments,
                           monthly_data=json.dumps(monthly_data))


# ═══════════════════════════════════════════════════════════════════════════════
#  PATIENT ROUTES
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/patients')
@login_required
def patients():
    h_id = current_user.hospital_id
    search = request.args.get('search', '')
    page = request.args.get('page', 1, type=int)
    query = Patient.query.filter_by(hospital_id=h_id)
    if search:
        query = query.filter(
            db.or_(
                Patient.first_name.ilike(f'%{search}%'),
                Patient.last_name.ilike(f'%{search}%'),
                Patient.patient_id.ilike(f'%{search}%'),
                Patient.phone.ilike(f'%{search}%')
            )
        )
    pagination = query.order_by(Patient.registered_at.desc()).paginate(
        page=page, per_page=15, error_out=False)
    return render_template('patients/list.html',
                           patients=pagination.items,
                           pagination=pagination,
                           search=search)


@app.route('/patients/new', methods=['GET', 'POST'])
@login_required
def new_patient():
    if not current_user.has_permission('register_patients') and \
       not current_user.has_permission('all'):
        flash('Permission denied.', 'danger')
        return redirect(url_for('patients'))

    if request.method == 'POST':
        h_id = current_user.hospital_id
        pid = generate_patient_id(h_id)
        dob_str = request.form.get('dob')
        dob = datetime.strptime(dob_str, '%Y-%m-%d').date() if dob_str else None

        patient = Patient(
            patient_id=pid,
            hospital_id=h_id,
            first_name=request.form['first_name'].strip(),
            last_name=request.form['last_name'].strip(),
            dob=dob,
            gender=request.form.get('gender'),
            blood_group=request.form.get('blood_group'),
            phone=request.form.get('phone', '').strip(),
            email=request.form.get('email', '').strip().lower(),
            address=request.form.get('address', '').strip(),
            city=request.form.get('city', '').strip(),
            emergency_contact_name=request.form.get('emergency_contact_name', '').strip(),
            emergency_contact_phone=request.form.get('emergency_contact_phone', '').strip(),
            insurance_provider=request.form.get('insurance_provider', '').strip(),
            insurance_id=request.form.get('insurance_id', '').strip(),
            allergies=request.form.get('allergies', '').strip(),
            chronic_conditions=request.form.get('chronic_conditions', '').strip(),
            registered_by=current_user.id
        )
        db.session.add(patient)
        db.session.commit()
        flash(f'Patient {patient.full_name} registered with ID: {pid}', 'success')
        return redirect(url_for('patient_detail', patient_id=patient.id))

    return render_template('patients/new.html')


@app.route('/patients/<int:patient_id>')
@login_required
def patient_detail(patient_id):
    patient = Patient.query.filter_by(
        id=patient_id, hospital_id=current_user.hospital_id).first_or_404()
    appointments = Appointment.query.filter_by(patient_id=patient.id).order_by(
        Appointment.appointment_date.desc()).all()
    records = MedicalRecord.query.filter_by(patient_id=patient.id).order_by(
        MedicalRecord.visit_date.desc()).all()
    bills = Bill.query.filter_by(patient_id=patient.id).order_by(
        Bill.bill_date.desc()).all()
    return render_template('patients/detail.html',
                           patient=patient,
                           appointments=appointments,
                           records=records,
                           bills=bills)


@app.route('/patients/<int:patient_id>/edit', methods=['GET', 'POST'])
@login_required
def edit_patient(patient_id):
    patient = Patient.query.filter_by(
        id=patient_id, hospital_id=current_user.hospital_id).first_or_404()
    if request.method == 'POST':
        patient.first_name = request.form['first_name'].strip()
        patient.last_name = request.form['last_name'].strip()
        dob_str = request.form.get('dob')
        patient.dob = datetime.strptime(dob_str, '%Y-%m-%d').date() if dob_str else None
        patient.gender = request.form.get('gender')
        patient.blood_group = request.form.get('blood_group')
        patient.phone = request.form.get('phone', '').strip()
        patient.email = request.form.get('email', '').strip().lower()
        patient.address = request.form.get('address', '').strip()
        patient.city = request.form.get('city', '').strip()
        patient.emergency_contact_name = request.form.get('emergency_contact_name', '').strip()
        patient.emergency_contact_phone = request.form.get('emergency_contact_phone', '').strip()
        patient.insurance_provider = request.form.get('insurance_provider', '').strip()
        patient.insurance_id = request.form.get('insurance_id', '').strip()
        patient.allergies = request.form.get('allergies', '').strip()
        patient.chronic_conditions = request.form.get('chronic_conditions', '').strip()
        db.session.commit()
        flash('Patient record updated.', 'success')
        return redirect(url_for('patient_detail', patient_id=patient.id))
    return render_template('patients/edit.html', patient=patient)


# ═══════════════════════════════════════════════════════════════════════════════
#  APPOINTMENT ROUTES
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/appointments')
@login_required
def appointments():
    h_id = current_user.hospital_id
    status_filter = request.args.get('status', '')
    date_filter = request.args.get('date', '')
    page = request.args.get('page', 1, type=int)

    query = Appointment.query.filter_by(hospital_id=h_id)
    if current_user.role == 'doctor':
        query = query.filter_by(doctor_id=current_user.id)
    if status_filter:
        query = query.filter_by(status=status_filter)
    if date_filter:
        try:
            filter_date = datetime.strptime(date_filter, '%Y-%m-%d').date()
            query = query.filter_by(appointment_date=filter_date)
        except ValueError:
            pass

    pagination = query.order_by(
        Appointment.appointment_date.desc(),
        Appointment.appointment_time.desc()
    ).paginate(page=page, per_page=15, error_out=False)

    doctors = User.query.filter_by(hospital_id=h_id, role='doctor', is_active=True).all()
    return render_template('appointments/list.html',
                           appointments=pagination.items,
                           pagination=pagination,
                           doctors=doctors,
                           status_filter=status_filter,
                           date_filter=date_filter)


@app.route('/appointments/new', methods=['GET', 'POST'])
@login_required
def new_appointment():
    h_id = current_user.hospital_id
    if request.method == 'POST':
        apt_id = generate_appointment_id(h_id)
        date_str = request.form.get('appointment_date')
        time_str = request.form.get('appointment_time')
        apt_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        apt_time = datetime.strptime(time_str, '%H:%M').time()

        appt = Appointment(
            appointment_id=apt_id,
            hospital_id=h_id,
            patient_id=int(request.form['patient_id']),
            doctor_id=int(request.form['doctor_id']),
            appointment_date=apt_date,
            appointment_time=apt_time,
            appointment_type=request.form.get('appointment_type', 'consultation'),
            reason=request.form.get('reason', '').strip(),
            department=request.form.get('department', '').strip(),
            created_by=current_user.id
        )
        db.session.add(appt)
        db.session.commit()
        flash(f'Appointment booked: {apt_id}', 'success')
        return redirect(url_for('appointments'))

    patients_list = Patient.query.filter_by(hospital_id=h_id, is_active=True).order_by(
        Patient.first_name).all()
    doctors = User.query.filter_by(hospital_id=h_id, role='doctor', is_active=True).all()
    return render_template('appointments/new.html',
                           patients=patients_list, doctors=doctors)


@app.route('/appointments/<int:apt_id>/status', methods=['POST'])
@login_required
def update_appointment_status(apt_id):
    appt = Appointment.query.filter_by(
        id=apt_id, hospital_id=current_user.hospital_id).first_or_404()
    new_status = request.form.get('status')
    if new_status in ['scheduled', 'confirmed', 'in_progress', 'completed', 'cancelled', 'no_show']:
        appt.status = new_status
        db.session.commit()
        flash('Appointment status updated.', 'success')
    return redirect(request.referrer or url_for('appointments'))


# ═══════════════════════════════════════════════════════════════════════════════
#  MEDICAL RECORDS ROUTES
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/records')
@login_required
def medical_records():
    h_id = current_user.hospital_id
    search = request.args.get('search', '')
    page = request.args.get('page', 1, type=int)

    query = MedicalRecord.query.filter_by(hospital_id=h_id)
    if current_user.role == 'doctor':
        query = query.filter_by(doctor_id=current_user.id)

    pagination = query.order_by(MedicalRecord.visit_date.desc()).paginate(
        page=page, per_page=15, error_out=False)

    return render_template('records/list.html',
                           records=pagination.items,
                           pagination=pagination,
                           search=search)


@app.route('/records/new', methods=['GET', 'POST'])
@login_required
def new_record():
    h_id = current_user.hospital_id
    if not current_user.has_permission('edit_records') and \
       not current_user.has_permission('all'):
        flash('Permission denied.', 'danger')
        return redirect(url_for('medical_records'))

    if request.method == 'POST':
        rec_id = generate_record_id(h_id)
        visit_date_str = request.form.get('visit_date')
        visit_date = datetime.strptime(visit_date_str, '%Y-%m-%d').date() if visit_date_str else date.today()
        follow_up_str = request.form.get('follow_up_date')
        follow_up = datetime.strptime(follow_up_str, '%Y-%m-%d').date() if follow_up_str else None

        # Build prescriptions JSON
        med_names = request.form.getlist('med_name[]')
        med_doses = request.form.getlist('med_dose[]')
        med_freq = request.form.getlist('med_freq[]')
        prescriptions = [{'name': n, 'dose': d, 'frequency': f}
                         for n, d, f in zip(med_names, med_doses, med_freq) if n]

        record = MedicalRecord(
            record_id=rec_id,
            hospital_id=h_id,
            patient_id=int(request.form['patient_id']),
            doctor_id=current_user.id if current_user.role == 'doctor' else int(request.form.get('doctor_id', current_user.id)),
            visit_date=visit_date,
            chief_complaint=request.form.get('chief_complaint', '').strip(),
            diagnosis=request.form.get('diagnosis', '').strip(),
            treatment_plan=request.form.get('treatment_plan', '').strip(),
            prescriptions=json.dumps(prescriptions),
            lab_tests=request.form.get('lab_tests', '').strip(),
            notes=request.form.get('notes', '').strip(),
            bp=request.form.get('bp', '').strip(),
            pulse=request.form.get('pulse', '').strip(),
            temperature=request.form.get('temperature', '').strip(),
            weight=request.form.get('weight', '').strip(),
            height=request.form.get('height', '').strip(),
            follow_up_date=follow_up
        )
        db.session.add(record)
        db.session.commit()
        flash(f'Medical record created: {rec_id}', 'success')
        return redirect(url_for('patient_detail', patient_id=record.patient_id))

    patients_list = Patient.query.filter_by(hospital_id=h_id, is_active=True).order_by(Patient.first_name).all()
    doctors = User.query.filter_by(hospital_id=h_id, role='doctor', is_active=True).all()
    patient_id = request.args.get('patient_id')
    return render_template('records/new.html',
                           patients=patients_list,
                           doctors=doctors,
                           selected_patient=patient_id)


@app.route('/records/<int:record_id>')
@login_required
def record_detail(record_id):
    record = MedicalRecord.query.filter_by(
        id=record_id, hospital_id=current_user.hospital_id).first_or_404()
    prescriptions = json.loads(record.prescriptions) if record.prescriptions else []
    return render_template('records/detail.html', record=record, prescriptions=prescriptions)


# ═══════════════════════════════════════════════════════════════════════════════
#  BILLING ROUTES
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/billing')
@login_required
def billing():
    h_id = current_user.hospital_id
    status_filter = request.args.get('status', '')
    page = request.args.get('page', 1, type=int)

    query = Bill.query.filter_by(hospital_id=h_id)
    if status_filter:
        query = query.filter_by(status=status_filter)

    pagination = query.order_by(Bill.bill_date.desc()).paginate(
        page=page, per_page=15, error_out=False)

    today = date.today()
    revenue_today = db.session.query(db.func.sum(Bill.amount_paid)).filter(
        Bill.hospital_id == h_id, Bill.bill_date == today).scalar() or 0
    revenue_month = db.session.query(db.func.sum(Bill.amount_paid)).filter(
        Bill.hospital_id == h_id,
        db.func.extract('month', Bill.bill_date) == today.month,
        db.func.extract('year', Bill.bill_date) == today.year
    ).scalar() or 0
    pending_amount = db.session.query(db.func.sum(Bill.total - Bill.amount_paid)).filter(
        Bill.hospital_id == h_id, Bill.status.in_(['pending', 'partial'])).scalar() or 0

    return render_template('billing/list.html',
                           bills=pagination.items,
                           pagination=pagination,
                           status_filter=status_filter,
                           revenue_today=revenue_today,
                           revenue_month=revenue_month,
                           pending_amount=pending_amount)


@app.route('/billing/new', methods=['GET', 'POST'])
@login_required
def new_bill():
    h_id = current_user.hospital_id
    if request.method == 'POST':
        bill_id = generate_bill_id(h_id)
        patient_id = int(request.form['patient_id'])

        descs = request.form.getlist('item_desc[]')
        qtys = request.form.getlist('item_qty[]')
        rates = request.form.getlist('item_rate[]')
        items = []
        subtotal = 0.0
        for desc, qty, rate in zip(descs, qtys, rates):
            if desc:
                qty_f = float(qty or 1)
                rate_f = float(rate or 0)
                amount = qty_f * rate_f
                subtotal += amount
                items.append({'desc': desc, 'qty': qty_f, 'rate': rate_f, 'amount': amount})

        tax_pct = float(request.form.get('tax_percent', 0))
        discount = float(request.form.get('discount', 0))
        tax_amount = (subtotal - discount) * tax_pct / 100
        total = subtotal - discount + tax_amount
        amount_paid = float(request.form.get('amount_paid', 0))
        status = 'paid' if amount_paid >= total else ('partial' if amount_paid > 0 else 'pending')

        due_date_str = request.form.get('due_date')
        due_date = datetime.strptime(due_date_str, '%Y-%m-%d').date() if due_date_str else None

        bill = Bill(
            bill_id=bill_id,
            hospital_id=h_id,
            patient_id=patient_id,
            items=json.dumps(items),
            subtotal=subtotal,
            tax_percent=tax_pct,
            tax_amount=tax_amount,
            discount=discount,
            total=total,
            amount_paid=amount_paid,
            payment_method=request.form.get('payment_method', ''),
            status=status,
            due_date=due_date,
            notes=request.form.get('notes', '').strip(),
            created_by=current_user.id
        )
        db.session.add(bill)
        db.session.commit()
        flash(f'Bill created: {bill_id}', 'success')
        return redirect(url_for('bill_detail', bill_id=bill.id))

    patients_list = Patient.query.filter_by(hospital_id=h_id, is_active=True).order_by(Patient.first_name).all()
    return render_template('billing/new.html', patients=patients_list)


@app.route('/billing/<int:bill_id>')
@login_required
def bill_detail(bill_id):
    bill = Bill.query.filter_by(
        id=bill_id, hospital_id=current_user.hospital_id).first_or_404()
    items = json.loads(bill.items) if bill.items else []
    return render_template('billing/detail.html', bill=bill, items=items)


@app.route('/billing/<int:bill_id>/pay', methods=['POST'])
@login_required
def record_payment(bill_id):
    bill = Bill.query.filter_by(
        id=bill_id, hospital_id=current_user.hospital_id).first_or_404()
    amount = float(request.form.get('amount', 0))
    bill.amount_paid += amount
    bill.payment_method = request.form.get('payment_method', bill.payment_method)
    if bill.amount_paid >= bill.total:
        bill.status = 'paid'
    elif bill.amount_paid > 0:
        bill.status = 'partial'
    db.session.commit()
    flash(f'Payment of ₹{amount:,.2f} recorded.', 'success')
    return redirect(url_for('bill_detail', bill_id=bill.id))


# ═══════════════════════════════════════════════════════════════════════════════
#  STAFF / TEAM MANAGEMENT (Admin only)
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/staff')
@login_required
@roles_required('admin')
def staff():
    h_id = current_user.hospital_id
    role_filter = request.args.get('role', '')
    query = User.query.filter_by(hospital_id=h_id)
    if role_filter:
        query = query.filter_by(role=role_filter)
    members = query.order_by(User.first_name).all()
    return render_template('staff/list.html', members=members, role_filter=role_filter)


@app.route('/staff/new', methods=['GET', 'POST'])
@login_required
@roles_required('admin')
def new_staff():
    h_id = current_user.hospital_id
    if request.method == 'POST':
        role = request.form.get('role', 'receptionist')
        email = request.form.get('email', '').strip().lower()
        if User.query.filter_by(email=email).first():
            flash('Email already registered.', 'danger')
            return render_template('staff/new.html', roles=ROLES)

        emp_id = generate_employee_id(h_id, role)
        user = User(
            employee_id=emp_id,
            hospital_id=h_id,
            first_name=request.form['first_name'].strip(),
            last_name=request.form['last_name'].strip(),
            email=email,
            phone=request.form.get('phone', '').strip(),
            role=role,
            specialization=request.form.get('specialization', '').strip(),
            department=request.form.get('department', '').strip()
        )
        user.set_password(request.form['password'])
        db.session.add(user)
        db.session.commit()
        flash(f'Staff member added: {emp_id}', 'success')
        return redirect(url_for('staff'))

    return render_template('staff/new.html', roles=ROLES)


@app.route('/staff/<int:user_id>/toggle', methods=['POST'])
@login_required
@roles_required('admin')
def toggle_staff(user_id):
    user = User.query.filter_by(
        id=user_id, hospital_id=current_user.hospital_id).first_or_404()
    if user.id == current_user.id:
        flash('Cannot deactivate yourself.', 'warning')
    else:
        user.is_active = not user.is_active
        db.session.commit()
        flash(f'User {"activated" if user.is_active else "deactivated"}.', 'success')
    return redirect(url_for('staff'))


# ═══════════════════════════════════════════════════════════════════════════════
#  DOCTORS PAGE (public within hospital)
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/doctors')
@login_required
def doctors():
    h_id = current_user.hospital_id
    doctors_list = User.query.filter_by(hospital_id=h_id, role='doctor', is_active=True).all()
    return render_template('doctors/list.html', doctors=doctors_list)


# ═══════════════════════════════════════════════════════════════════════════════
#  REPORTS
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/reports')
@login_required
def reports():
    h_id = current_user.hospital_id
    today = date.today()
    first_of_month = today.replace(day=1)

    # Revenue by month (last 12 months)
    revenue_data = []
    for i in range(11, -1, -1):
        m = today.replace(day=1) - timedelta(days=i * 30)
        rev = db.session.query(db.func.sum(Bill.amount_paid)).filter(
            Bill.hospital_id == h_id,
            db.func.extract('month', Bill.bill_date) == m.month,
            db.func.extract('year', Bill.bill_date) == m.year
        ).scalar() or 0
        revenue_data.append({'month': m.strftime('%b %Y'), 'revenue': float(rev)})

    # Appointments by status
    apt_stats = db.session.query(
        Appointment.status, db.func.count(Appointment.id)
    ).filter_by(hospital_id=h_id).group_by(Appointment.status).all()

    # Patients by gender
    gender_stats = db.session.query(
        Patient.gender, db.func.count(Patient.id)
    ).filter_by(hospital_id=h_id).group_by(Patient.gender).all()

    return render_template('reports.html',
                           revenue_data=json.dumps(revenue_data),
                           apt_stats=json.dumps([{'status': s, 'count': c} for s, c in apt_stats]),
                           gender_stats=json.dumps([{'gender': g or 'Unknown', 'count': c} for g, c in gender_stats]))


# ═══════════════════════════════════════════════════════════════════════════════
#  PROFILE
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    if request.method == 'POST':
        current_user.first_name = request.form['first_name'].strip()
        current_user.last_name = request.form['last_name'].strip()
        current_user.phone = request.form.get('phone', '').strip()
        current_user.specialization = request.form.get('specialization', '').strip()
        current_user.department = request.form.get('department', '').strip()

        new_password = request.form.get('new_password')
        if new_password:
            if not current_user.check_password(request.form.get('current_password', '')):
                flash('Current password is incorrect.', 'danger')
                return render_template('profile.html')
            if len(new_password) < 8:
                flash('New password must be at least 8 characters.', 'danger')
                return render_template('profile.html')
            current_user.set_password(new_password)

        db.session.commit()
        flash('Profile updated.', 'success')

    return render_template('profile.html')


# ═══════════════════════════════════════════════════════════════════════════════
#  API ENDPOINTS (for AJAX)
# ═══════════════════════════════════════════════════════════════════════════════
@app.route('/api/patients/search')
@login_required
def api_patient_search():
    q = request.args.get('q', '')
    patients_list = Patient.query.filter(
        Patient.hospital_id == current_user.hospital_id,
        db.or_(
            Patient.first_name.ilike(f'%{q}%'),
            Patient.last_name.ilike(f'%{q}%'),
            Patient.patient_id.ilike(f'%{q}%')
        )
    ).limit(10).all()
    return jsonify([{
        'id': p.id,
        'text': f'{p.full_name} ({p.patient_id})',
        'name': p.full_name,
        'patient_id': p.patient_id,
        'phone': p.phone or ''
    } for p in patients_list])


@app.route('/api/doctors')
@login_required
def api_doctors():
    doctors_list = User.query.filter_by(
        hospital_id=current_user.hospital_id,
        role='doctor', is_active=True).all()
    return jsonify([{
        'id': d.id,
        'name': d.full_name,
        'specialization': d.specialization or '',
        'department': d.department or ''
    } for d in doctors_list])


@app.route('/api/dashboard/stats')
@login_required
def api_dashboard_stats():
    h_id = current_user.hospital_id
    today = date.today()
    return jsonify({
        'patients': Patient.query.filter_by(hospital_id=h_id, is_active=True).count(),
        'appointments_today': Appointment.query.filter_by(
            hospital_id=h_id, appointment_date=today).count(),
        'doctors': User.query.filter_by(hospital_id=h_id, role='doctor', is_active=True).count(),
        'pending_bills': Bill.query.filter_by(hospital_id=h_id, status='pending').count()
    })


# ═══════════════════════════════════════════════════════════════════════════════
#  DB INIT & SEEDING
# ═══════════════════════════════════════════════════════════════════════════════
def init_db():
    """Initialize database tables — creates all tables if they don't exist."""
    with app.app_context():
        try:
            db.create_all()
            print("✅ Database tables ready.")
        except Exception as e:
            err = str(e)
            if 'permission denied' in err.lower() or 'insufficient privilege' in err.lower():
                print("\n" + "="*60)
                print("❌  PostgreSQL PERMISSION ERROR")
                print("="*60)
                print("Your PostgreSQL user doesn't have CREATE TABLE rights.")
                print("\nFix option 1 — Grant permissions (run in psql as superuser):")
                print("  GRANT ALL ON SCHEMA public TO hms_user;")
                print("  GRANT ALL PRIVILEGES ON DATABASE hms_db TO hms_user;")
                print("\nFix option 2 — Use SQLite instead (easiest!):")
                print("  Delete or comment out DATABASE_URL in your .env file,")
                print("  then run python app.py again.")
                print("="*60 + "\n")
            elif 'could not connect' in err.lower() or 'connection refused' in err.lower():
                print("\n" + "="*60)
                print("❌  Cannot connect to PostgreSQL")
                print("="*60)
                print("Make sure PostgreSQL is running, or remove DATABASE_URL")
                print("from .env to use SQLite instead.")
                print("="*60 + "\n")
            else:
                print(f"\n❌ Database error: {e}\n")
            raise SystemExit(1)


def seed_demo_data():
    """
    Seed demo hospital + all 7 role accounts.
    Smart: safe to run on existing DBs — patches in missing accounts.
    Delete hms.db (or run reset_demo()) to start fresh.
    """
    with app.app_context():
        # ── Ensure demo hospital exists ───────────────────────────────────────
        hospital = Hospital.query.filter_by(hospital_id="HMS-0001").first()
        if not hospital:
            hospital = Hospital(
                hospital_id="HMS-0001",
                name="MediCore General Hospital",
                email="admin@medicore.com",
                phone="+91-9876543210",
                address="123 Healthcare Avenue",
                city="Chennai", state="Tamil Nadu", country="India",
                subscription_plan="pro"
            )
            db.session.add(hospital)
            db.session.flush()
            print("  + Created demo hospital: HMS-0001")
        else:
            print(f"  = Hospital HMS-0001 exists (id={hospital.id})")

        # ── All 7 demo accounts — idempotent (skip if email exists) ──────────
        accounts = [
            ("ADM-0001-0001", "Super",   "Admin",  "admin@medicore.com",        "admin",        "Admin@1234",  None,          "Administration"),
            ("DOC-0001-0001", "Arjun",   "Sharma", "dr.arjun@medicore.com",     "doctor",       "Doctor@1234", "Cardiology",  "Cardiology"),
            ("DOC-0001-0002", "Priya",   "Nair",   "dr.priya@medicore.com",     "doctor",       "Doctor@1234", "Neurology",   "Neurology"),
            ("DOC-0001-0003", "Ravi",    "Kumar",  "dr.ravi@medicore.com",      "doctor",       "Doctor@1234", "Orthopedics", "Orthopedics"),
            ("RCP-0001-0001", "Meera",   "Patel",  "receptionist@medicore.com", "receptionist", "Staff@1234",  None,          "Front Desk"),
            ("NRS-0001-0001", "Sunita",  "Rao",    "nurse@medicore.com",        "nurse",        "Staff@1234",  None,          "General Ward"),
            ("FAC-0001-0001", "Karthik", "Menon",  "facilitator@medicore.com",  "facilitator",  "Staff@1234",  None,          "Operations"),
            ("ITS-0001-0001", "Dev",     "Nair",   "it@medicore.com",           "it_support",   "Staff@1234",  None,          "IT"),
        ]

        added = []
        for emp_id, fn, ln, email, role, pwd, spec, dept in accounts:
            if User.query.filter_by(email=email).first():
                continue  # already exists — skip
            u = User(
                employee_id=emp_id, hospital_id=hospital.id,
                first_name=fn, last_name=ln, email=email,
                role=role, specialization=spec, department=dept
            )
            u.set_password(pwd)
            db.session.add(u)
            added.append(f"{role}: {email}")

        db.session.commit()

        if added:
            print(f"  + Added {len(added)} new account(s):")
            for a in added: print(f"      {a}")
        else:
            print("  = All demo accounts already present.")

        print("\n  ┌─────────────────────────────────────────────────────────────┐")
        print("  │                    DEMO LOGIN CREDENTIALS                     │")
        print("  ├──────────────────┬───────────────────────────────┬────────────┤")
        print("  │ Role             │ Email                         │ Password   │")
        print("  ├──────────────────┼───────────────────────────────┼────────────┤")
        print("  │ Admin            │ admin@medicore.com            │ Admin@1234 │")
        print("  │ Doctor (Arjun)   │ dr.arjun@medicore.com         │ Doctor@1234│")
        print("  │ Doctor (Priya)   │ dr.priya@medicore.com         │ Doctor@1234│")
        print("  │ Doctor (Ravi)    │ dr.ravi@medicore.com          │ Doctor@1234│")
        print("  │ Receptionist     │ receptionist@medicore.com     │ Staff@1234 │")
        print("  │ Nurse            │ nurse@medicore.com            │ Staff@1234 │")
        print("  │ Facilitator      │ facilitator@medicore.com      │ Staff@1234 │")
        print("  │ IT Support       │ it@medicore.com               │ Staff@1234 │")
        print("  └──────────────────┴───────────────────────────────┴────────────┘")


# ═══════════════════════════════════════════════════════════════════════════════
#  MAIN ENTRY
# ═══════════════════════════════════════════════════════════════════════════════
if __name__ == '__main__':
    init_db()
    seed_demo_data()
    app.run(debug=True, host='0.0.0.0', port=5000)
