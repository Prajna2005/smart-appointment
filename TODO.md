# TODO List for Smart Appointment System

## Completed Tasks
- [x] Create separate forms: PatientRegisterForm, DoctorRegisterForm, PatientLoginForm, DoctorLoginForm
- [x] Add routes: /patient/login, /patient/register, /doctor/login, /doctor/register
- [x] Create templates: patient_login.html, patient_register.html, doctor_login.html, doctor_register.html
- [x] Update doctor_dashboard.html: Show all appointments grouped by date, listing patient names and times
- [x] Add admin routes: /admin/users, /admin/appointments (were referenced by templates but missing from app.py — added)
- [x] Create templates: admin_users.html, admin_appointments.html
- [x] Update base.html: Add separate login/register links for patients and doctors (nav dropdowns now link to the real pages instead of dead endpoints)
- [x] Update app.py: Add form imports and new routes, modify /register and /login to redirect appropriately
- [x] Add working admin login (`/login`) using the seeded admin@example.com / adminpass account
- [x] Test separate logins/registers — patient and doctor register → login → dashboard all verified working
- [x] Verify doctor views all appointments — confirmed via /doctor/appointments
- [x] Check admin views all data — confirmed via /admin/users and /admin/appointments, including delete actions
- [x] Update navigation links in base.html for separate login/register
- [x] Ensure logout functionality works for both users and doctors — confirmed session clears and protected routes redirect to login
- [x] Confirm data persistence after logout and relogin — confirmed profile/schedule edits persist correctly

## Bugs found & fixed during testing
- [x] Doctor registration crashed (500): app.py referenced form.age/form.gender/form.phone on DoctorRegisterForm, which doesn't collect those fields
- [x] Admin account had no way to log in — /login was a dead redirect to /
- [x] /admin/users and /admin/appointments returned 404 despite templates already existing
- [x] /doctor/<id> crashed (500) for a non-existent doctor ID instead of showing a friendly message
- [x] /doctor/profile crashed (500): template used form.specialization, which wasn't defined on DoctorProfileForm
- [x] /doctor/schedule crashed (500): template used form.available_days, which wasn't defined on ScheduleForm

## Housekeeping
- [x] Removed stale scratch files (SM.py, debug_templates.py, check_db.py) — leftover debugging scripts from earlier TemplateNotFound issues, no longer needed
- [x] Removed unused duplicate DB files (instance/app.db, smart_appointment.db) — the app only reads instance/site.db
- [x] Added .gitignore so .venv/, __pycache__/, and *.db stop getting committed
- [x] Fixed scripts/check_templates.py smoke test (was broken — wrong import path, url_for outside request context) and expanded it to cover the routes above

## Remaining / worth doing next
- [ ] Turn CSRF protection back on (WTF_CSRF_ENABLED = True in app.py) before any real deployment — currently disabled for local testing convenience
- [ ] Move SECRET_KEY, Razorpay keys, and mail config to a real .env file rather than defaults in app.py
- [ ] Consider letting admin edit/deactivate doctors from /admin/users in addition to delete
