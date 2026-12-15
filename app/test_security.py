from datetime import timedelta
import json

from django.contrib.auth.models import Permission, User
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Product, SecurityEvent


class SecurityTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("worker", is_staff=True)
        self.mine = Product.objects.create(owner=self.user, name="센서", price=100)
        self.other = Product.objects.create(owner=User.objects.create_user("buyer"), name="모터", price=200)
        self.client.force_login(self.user)

    def grant(self, code):
        self.user.user_permissions.add(Permission.objects.get(content_type__app_label="app", codename=code))

    def test_staff_does_not_expand_scope(self):
        url = reverse("edit_product", args=[self.other.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertTrue(SecurityEvent.objects.filter(event="product_unavailable").exists())
        self.grant("manage_all_stock")
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get("/history/?export=csv").status_code, 403)

    def test_export_policy_and_cache(self):
        self.assertNotContains(self.client.get("/history/"), "CSV 다운로드")
        self.assertEqual(self.client.get("/history/?export=csv").status_code, 403)
        self.assertEqual(SecurityEvent.objects.first().event, "access_denied")
        self.grant("export_history")
        response = self.client.get("/history/?export=csv")
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(SecurityEvent.objects.first().event, "csv_generated")
        self.assertNotContains(self.client.get("/products/"), "모터")

    def test_adjust_requires_separate_grant(self):
        self.grant("manage_all_stock")
        url = reverse("movement", args=[self.mine.pk])
        self.assertEqual(self.client.post(url, {"kind": "ADJUST"}).status_code, 403)
        self.assertFalse(self.mine.movements.exists())

    def test_dashboard_window_and_permission(self):
        self.assertEqual(self.client.get("/security/").status_code, 403)
        self.grant("view_securityevent")
        for _ in range(5):
            SecurityEvent.objects.create(event="login_failed")
        self.assertContains(self.client.get("/security/"), "5건 이상")
        SecurityEvent.objects.filter(pk=SecurityEvent.objects.first().pk).update(
            created_at=timezone.now() - timedelta(minutes=6))
        self.assertNotContains(self.client.get("/security/"), "5건 이상")
        self.assertNotContains(self.client.get("/security/?alerts=1"), "login_success")
        self.assertNotContains(self.client.get("/products/"), "모터")

    def test_login_log_omits_credentials(self):
        self.client.logout()
        with self.assertLogs("stockflow.audit") as logs, self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("login"), {"username": "private-name", "password": "private-value"})
        line = logs.records[0].getMessage()
        self.assertEqual(json.loads(line)["action"], "login_failed")
        self.assertNotIn("private", line)
