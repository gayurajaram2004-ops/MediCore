[README.md](https://github.com/user-attachments/files/26607616/README.md)
# 🏥 MediCore HMS

<div align="center">

![MediCore HMS](https://img.shields.io/badge/MediCore-Hospital%20Management%20System-1a56db?style=for-the-badge&logo=flask&logoColor=white)

**A modern, multi-tenant SaaS Hospital Management System**
Built with Flask · PostgreSQL · Bootstrap 5 · Docker

<br/>

[![Python](https://img.shields.io/badge/Python-3.9+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Flask](https://img.shields.io/badge/Flask-3.0.0-000000?style=flat-square&logo=flask&logoColor=white)](https://flask.palletsprojects.com)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-15-336791?style=flat-square&logo=postgresql&logoColor=white)](https://postgresql.org)
[![Bootstrap](https://img.shields.io/badge/Bootstrap-5.3-7952B3?style=flat-square&logo=bootstrap&logoColor=white)](https://getbootstrap.com)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?style=flat-square&logo=docker&logoColor=white)](https://docker.com)
[![License](https://img.shields.io/badge/License-MIT-22c55e?style=flat-square)](LICENSE)

<br/>

[🚀 Quick Start](#-quick-start) · [✨ Features](#-features) · [🔑 Demo Credentials](#-demo-credentials) · [🐳 Docker](#-docker-deployment) · [📋 API](#-api-endpoints)

</div>

---

## 🌟 Overview

MediCore HMS is a **production-ready, multi-tenant hospital management platform** that lets multiple hospitals operate independently on a single deployment. Each hospital gets complete data isolation — staff from Hospital A can never see Hospital B's patients, appointments, or records.

The system supports **6 distinct roles**, each with a tailored dashboard and permission set, making it suitable for real-world healthcare operations.

> **Built as a SaaS platform** — hospitals self-register, admins add their team, and everyone gets role-appropriate access immediately.

---

## ✨ Features

### Core Modules

| Module | Description |
|--------|-------------|
| **Patient Registration** | Full profiles with medical history, insurance, allergies, emergency contacts |
| **Appointment Booking** | Schedule, confirm, track appointments with doctor assignment |
| **Medical Records** | Digital visit records — diagnosis, prescriptions, vitals, lab tests |
| **Billing System** | Itemised invoices, tax/discount, payment tracking, print-ready view |
| **Doctor Management** | Directory with specializations, departments, one-click booking |
| **Staff Management** | Admin adds team members with role assignment |
| **Reports & Analytics** | Revenue charts, appointment trends, demographics (Chart.js) |

### Security & Architecture

- **Multi-tenant isolation** — every query scoped to `hospital_id`
- **Role-Based Access Control** — 6 roles with granular permission decorators
- **Password hashing** — Werkzeug secure hashing
- **Session management** — Flask-Login with remember-me
- **SQLite fallback** — works locally with zero database setup

### UI/UX

- Clean sidebar navigation with role-aware menu
- Responsive Bootstrap 5 throughout
- Interactive landing page with scroll animations
- Click-to-fill demo credentials on login page
- Real-time billing calculator with live totals
- Print-ready invoice view
- Chart.js powered analytics

---

## 🛠 Tech Stack

| Layer | Technology |
|-------|-----------|
| **Language** | Python 3.9+ |
| **Framework** | Flask 3.0 |
| **ORM** | SQLAlchemy 2.0 + Flask-SQLAlchemy |
| **Database** | PostgreSQL 15 (SQLite for local dev) |
| **Auth** | Flask-Login 0.6 |
| **Frontend** | Bootstrap 5.3, Bootstrap Icons, Chart.js |
| **Templating** | Jinja2 (22 templates) |
| **WSGI** | Gunicorn (production) |
| **Container** | Docker + Docker Compose |

---

## 📁 Project Structure

```
medicore-hms/
├── app.py                    # Main app — models, routes, startup
├── setup.py                  # One-click setup — generates all templates
├── requirements.txt          # Python dependencies
├── Dockerfile                # Docker image definition
├── docker-compose.yml        # Multi-service orchestration
├── init_postgres.sql         # PostgreSQL permissions init script
├── .dockerignore             # Docker build exclusions
├── .env                      # Environment config
└── templates/
    ├── base.html             # Master layout + sidebar
    ├── landing.html          # Public marketing page
    ├── dashboard.html        # Main dashboard
    ├── reports.html          # Analytics + charts
    ├── profile.html          # User profile
    ├── auth/
    │   ├── login.html        # Login with demo credentials
    │   └── register.html     # Hospital self-registration
    ├── patients/             # list, new, detail, edit
    ├── appointments/         # list, new
    ├── records/              # list, new, detail
    ├── billing/              # list, new, detail
    ├── staff/                # list, new
    └── doctors/              # list
```

---

## 🚀 Quick Start

### Option 1 — Local dev (SQLite, zero config)

```bash
# Clone
git clone https://github.com/yourusername/medicore-hms.git
cd medicore-hms

# Install
pip install Flask Flask-SQLAlchemy Flask-Login Werkzeug python-dotenv SQLAlchemy

# Generate templates
python setup.py

# Run
python app.py
```

Open **http://localhost:5000** — DB and demo accounts created automatically.

---

### Option 2 — Local with PostgreSQL

```bash
# In psql as superuser
CREATE DATABASE hms_db;
CREATE USER hms_user WITH PASSWORD 'hms_password';
GRANT ALL PRIVILEGES ON DATABASE hms_db TO hms_user;
GRANT ALL ON SCHEMA public TO hms_user;
```

Uncomment `DATABASE_URL` in `.env`:
```env
DATABASE_URL=postgresql://hms_user:hms_password@localhost:5432/hms_db
```

```bash
pip install -r requirements.txt
python setup.py
python app.py
```

---

### Option 3 — Docker (recommended)

```bash
docker-compose up --build
```

Open **http://localhost:5000** after you see `Listening at: http://0.0.0.0:5000`

---

## 🔑 Demo Credentials

All 8 accounts are seeded automatically on first run. Click any row on the login page to auto-fill.

| Role | Email | Password | Access |
|------|-------|----------|--------|
| 🛡️ Admin | `admin@medicore.com` | `Admin@1234` | Full system |
| 👨‍⚕️ Doctor | `dr.arjun@medicore.com` | `Doctor@1234` | Records, prescriptions |
| 👩‍⚕️ Doctor | `dr.priya@medicore.com` | `Doctor@1234` | Records, prescriptions |
| 🩺 Doctor | `dr.ravi@medicore.com` | `Doctor@1234` | Records, prescriptions |
| 🗂️ Receptionist | `receptionist@medicore.com` | `Staff@1234` | Patients, booking, billing |
| 💉 Nurse | `nurse@medicore.com` | `Staff@1234` | Vitals, clinical notes |
| 📊 Facilitator | `facilitator@medicore.com` | `Staff@1234` | Reports, resources |
| 💻 IT Support | `it@medicore.com` | `Staff@1234` | System, users |

> **Tip:** If some accounts show "invalid" — delete `hms.db` and restart `python app.py`. The seeder will add any missing accounts automatically.

---

## 🔐 Role-Based Access Control

Each role has a distinct permission set enforced via decorators on every route:

```python
@permission_required('edit_records')     # permission-level check
@roles_required('admin', 'doctor')       # role-level check
```

| Permission | Admin | Doctor | Nurse | Receptionist | Facilitator | IT |
|------------|:-----:|:------:|:-----:|:------------:|:-----------:|:--:|
| Full access | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| Register patients | ✅ | ❌ | ❌ | ✅ | ❌ | ❌ |
| View patients | ✅ | ✅ | ✅ | ✅ | ✅ | ❌ |
| Edit medical records | ✅ | ✅ | ❌ | ❌ | ❌ | ❌ |
| Update vitals | ✅ | ✅ | ✅ | ❌ | ❌ | ❌ |
| Book appointments | ✅ | ✅ | ❌ | ✅ | ❌ | ❌ |
| Process billing | ✅ | ❌ | ❌ | ✅ | ❌ | ❌ |
| View reports | ✅ | ❌ | ❌ | ❌ | ✅ | ❌ |
| Manage staff | ✅ | ❌ | ❌ | ❌ | ❌ | ❌ |
| System access | ✅ | ❌ | ❌ | ❌ | ❌ | ✅ |

---

## 🐳 Docker Deployment

### Start

```bash
# First time (builds everything)
docker-compose up --build

# Background
docker-compose up -d --build

# Stop (keeps data)
docker-compose down

# Stop + wipe all data
docker-compose down -v
```

### Logs & debugging

```bash
docker-compose logs -f web         # web app logs
docker-compose logs -f db          # postgres logs
docker-compose ps                  # container status
docker stats                       # resource usage
```

### Database access

```bash
# Open PostgreSQL shell
docker exec -it hms_postgres psql -U hms_user -d hms_db

# Quick query
docker exec -it hms_postgres psql -U hms_user -d hms_db \
  -c "SELECT email, role FROM users;"

# Backup
docker exec hms_postgres pg_dump -U hms_user hms_db > backup.sql
```

### Share via Docker Hub

```bash
docker build -t yourusername/medicore-hms:latest .
docker push yourusername/medicore-hms:latest

# Anyone can run it with:
docker run -p 5000:5000 yourusername/medicore-hms:latest
```

### Share offline via tar

```bash
# Export
docker save medicore-hms:latest -o medicore-hms.tar

# Recipient imports and runs
docker load -i medicore-hms.tar
docker run -p 5000:5000 medicore-hms:latest
```

---

## 🏢 Multi-Tenant Architecture

Every table has a `hospital_id` foreign key. All queries are automatically scoped:

```python
# Automatic isolation on every query
Patient.query.filter_by(hospital_id=current_user.hospital_id)
Bill.query.filter_by(hospital_id=current_user.hospital_id)
```

When a hospital registers, it gets a unique ID (e.g. `HMS-0001`). All their staff are bound to that ID — cross-hospital data access is architecturally impossible.

---

## 🏷️ ID System

| Entity | Format | Example |
|--------|--------|---------|
| Hospital | `HMS-XXXX` | `HMS-0001` |
| Admin | `ADM-HHHH-EEEE` | `ADM-0001-0001` |
| Doctor | `DOC-HHHH-EEEE` | `DOC-0001-0003` |
| Patient | `PAT-XXXXXX` | `PAT-000042` |
| Appointment | `APT-XXXXXX` | `APT-000017` |
| Medical Record | `REC-XXXXXX` | `REC-000005` |
| Bill | `BIL-XXXXXX` | `BIL-000012` |

---

## 📋 API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/welcome` | Landing page |
| `GET/POST` | `/login` | User login |
| `GET/POST` | `/register` | Hospital registration |
| `GET` | `/dashboard` | Main dashboard |
| `GET` | `/patients` | Patient list + search |
| `GET/POST` | `/patients/new` | Register patient |
| `GET` | `/patients/<id>` | Patient detail |
| `GET/POST` | `/appointments/new` | Book appointment |
| `GET` | `/appointments` | Appointment list |
| `POST` | `/appointments/<id>/status` | Update status |
| `GET/POST` | `/records/new` | Create medical record |
| `GET` | `/records/<id>` | View record |
| `GET/POST` | `/billing/new` | Create invoice |
| `POST` | `/billing/<id>/pay` | Record payment |
| `GET` | `/staff` | Staff list (admin) |
| `GET/POST` | `/staff/new` | Add staff (admin) |
| `GET` | `/reports` | Analytics |
| `GET` | `/api/patients/search` | Patient search (AJAX) |
| `GET` | `/api/doctors` | Doctor list (AJAX) |

---

## ⚙️ Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Flask session secret | `dev-secret-key-2024` |
| `DATABASE_URL` | DB connection string | SQLite `hms.db` |
| `FLASK_ENV` | `development` or `production` | `development` |

Generate a production secret key:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

---

## 🤝 Contributing

```bash
git checkout -b feature/your-feature-name
# make changes
git commit -m "feat: describe your change"
git push origin feature/your-feature-name
# open a Pull Request
```

### Contribution ideas
- [ ] Email notifications for appointments
- [ ] PDF export for records and invoices
- [ ] Patient self-service portal
- [ ] REST API with JWT authentication
- [ ] Dark mode toggle
- [ ] Mobile app (React Native / Flutter)
- [ ] SMS reminders via Twilio
- [ ] Two-factor authentication

---

## 📄 License

Licensed under the **MIT License** — free to use, modify, and distribute.  
See [LICENSE](LICENSE) for full details.

---

<div align="center">

**MediCore HMS** · © 2026 · Flask · PostgreSQL · Bootstrap 5 · Docker

⭐ **Star this repo if it helped you!** ⭐

</div>
