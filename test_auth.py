import os
import tempfile
import unittest

from werkzeug.security import check_password_hash

import app as auth_app


class AuthenticationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        auth_app.app.config.update(
            TESTING=True,
            DATABASE=os.path.join(self.temp_dir.name, "users.sqlite3"),
            SECRET_KEY="test-session-secret",
        )
        auth_app.init_database()
        self.client = auth_app.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def csrf_token(self):
        response = self.client.get("/api/auth/csrf")
        return response.get_json()["csrfToken"]

    def register(self, email="customer@example.com", next_path="/checkout.html"):
        return self.client.post(
            "/api/auth/register",
            json={
                "name": "Lisa Customer",
                "email": email,
                "password": "a-secure-password",
                "next": next_path,
            },
            headers={"X-CSRF-Token": self.csrf_token()},
        )

    def test_registration_hashes_password_and_signs_in(self):
        response = self.register(email="Customer@Example.com")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json()["redirect"], "/checkout.html")
        with auth_app.get_connection() as connection:
            user = connection.execute(
                "SELECT email, password_hash FROM users"
            ).fetchone()
        self.assertEqual(user["email"], "customer@example.com")
        self.assertNotEqual(user["password_hash"], "a-secure-password")
        self.assertTrue(check_password_hash(user["password_hash"], "a-secure-password"))
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_checkout_requires_a_signed_in_account(self):
        response = self.client.get("/checkout.html")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/auth.html?next=/checkout.html", response.headers["Location"])

        self.register()
        response = self.client.get("/checkout.html")
        self.assertEqual(response.status_code, 200)
        response.close()

    def test_only_public_site_files_are_served(self):
        response = self.client.get("/auth.html")
        self.assertEqual(response.status_code, 200)
        response.close()
        self.assertEqual(self.client.get("/app.py").status_code, 404)

    def test_login_and_logout(self):
        self.register()
        token = self.csrf_token()
        logout_response = self.client.post(
            "/api/auth/logout", headers={"X-CSRF-Token": token}
        )
        self.assertEqual(logout_response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 401)

        token = self.csrf_token()
        failed_login = self.client.post(
            "/api/auth/login",
            json={"email": "customer@example.com", "password": "incorrect-password"},
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(failed_login.status_code, 401)

        login_response = self.client.post(
            "/api/auth/login",
            json={"email": "CUSTOMER@example.com", "password": "a-secure-password"},
            headers={"X-CSRF-Token": token},
        )
        self.assertEqual(login_response.status_code, 200)
        self.assertEqual(self.client.get("/api/auth/me").status_code, 200)

    def test_rejects_bad_csrf_duplicate_accounts_and_external_redirects(self):
        self.assertEqual(
            self.client.post(
                "/api/auth/register",
                json={"name": "Lisa Customer", "email": "bad@example.com", "password": "a-secure-password"},
            ).status_code,
            400,
        )
        self.assertEqual(self.register(next_path="https://example.com").get_json()["redirect"], "/")
        self.assertEqual(self.register().status_code, 409)

    def test_rejects_invalid_registration_field_types(self):
        response = self.client.post(
            "/api/auth/register",
            json={"name": [], "email": {}, "password": None},
            headers={"X-CSRF-Token": self.csrf_token()},
        )
        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main()
