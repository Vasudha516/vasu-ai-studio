from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

User = get_user_model()


class AuthTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_homepage_loads_for_anonymous(self):
        resp = self.client.get(reverse("home"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "VASU AI STUDIO")

    def test_signup_creates_user_profile_and_logs_in(self):
        resp = self.client.post(
            reverse("signup"),
            {
                "username": "vasu",
                "email": "vasu@example.com",
                "password1": "Str0ng-pass-123",
                "password2": "Str0ng-pass-123",
                "accept_terms": "on",
            },
        )
        self.assertEqual(resp.status_code, 302)
        user = User.objects.get(username="vasu")
        self.assertTrue(hasattr(user, "profile"))
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_signup_requires_terms(self):
        resp = self.client.post(
            reverse("signup"),
            {"username": "x", "email": "x@example.com", "password1": "Str0ng-pass-123", "password2": "Str0ng-pass-123"},
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="x").exists())

    def test_duplicate_email_rejected(self):
        User.objects.create_user("a", "dup@example.com", "Str0ng-pass-123")
        resp = self.client.post(
            reverse("signup"),
            {
                "username": "b",
                "email": "DUP@example.com",
                "password1": "Str0ng-pass-123",
                "password2": "Str0ng-pass-123",
                "accept_terms": "on",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(User.objects.filter(username="b").exists())

    def test_login_with_email_and_logout(self):
        User.objects.create_user("papa", "papa@example.com", "Str0ng-pass-123")
        resp = self.client.post(reverse("login"), {"username": "papa@example.com", "password": "Str0ng-pass-123"})
        self.assertEqual(resp.status_code, 302)
        self.assertIn("_auth_user_id", self.client.session)
        self.client.post(reverse("logout"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_bad_login_rejected(self):
        User.objects.create_user("papa", "papa@example.com", "Str0ng-pass-123")
        self.client.post(reverse("login"), {"username": "papa", "password": "wrong"})
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_dashboard_requires_login(self):
        resp = self.client.get(reverse("photo_to_video"))
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/accounts/login/", resp["Location"])

    def test_password_reset_page_loads(self):
        self.assertEqual(self.client.get(reverse("password_reset")).status_code, 200)
