#!/usr/bin/env python3
"""Quick smoke test: ensure key templates/routes render and don't error out.

Usage: python scripts/check_templates.py
(Run from the project root, or it won't find the app module.)
Exits with code 0 on success, 1 on failure and prints errors.
"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app import create_app
from flask import url_for


def main():
    app = create_app()
    errors = []

    # Check url building (needs a request context to resolve, not just app context)
    with app.test_request_context():
        try:
            _ = url_for('index')
        except Exception as e:
            errors.append(f"url_for('index') failed: {e}")
        try:
            _ = url_for('avatar', doctor_id=1)
        except Exception as e:
            errors.append(f"url_for('avatar', doctor_id=1) failed: {e}")

    # Use the test client to GET pages that render templates
    with app.test_client() as client:
        public_routes = [
            '/', '/patient/login', '/patient/register',
            '/doctor/login', '/doctor/register', '/login',
            '/search', '/feedback', '/doctor/1',
        ]
        for route in public_routes:
            r = client.get(route)
            if r.status_code != 200:
                errors.append(f"GET {route} returned status {r.status_code}")

        # doctor/9999 doesn't exist - should redirect gracefully, not 500
        r = client.get('/doctor/9999')
        if r.status_code >= 500:
            errors.append(f"GET /doctor/9999 returned status {r.status_code} (should redirect, not error)")

    if errors:
        print('TEMPLATE CHECK FAILED')
        for e in errors:
            print(' -', e)
        sys.exit(1)

    print('TEMPLATE CHECK PASSED: key routes render without errors')
    sys.exit(0)


if __name__ == '__main__':
    main()
