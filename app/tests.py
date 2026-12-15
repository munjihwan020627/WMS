import uuid
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from .models import Product, StockMovement, SecurityEvent
from .services import move_stock


class InventoryTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("operator", password="test-password")
        self.other = get_user_model().objects.create_user("other")
        self.product = Product.objects.create(owner=self.user, name="허브", price=1000)
        self.client.force_login(self.user)

    def move(self, kind="IN", quantity=10, **kwargs):
        data = dict(user=self.user, product_id=self.product.pk, kind=kind, quantity=quantity,
                    reason="입출고 테스트", reference="TEST", request_id=uuid.uuid4())
        data.update(kwargs)
        return move_stock(**data)

    def test_in_out_and_balances(self):
        self.move()
        movement = self.move("OUT", 3)
        self.product.refresh_from_db()
        self.assertEqual((self.product.quantity, movement.balance_after), (7, 7))

    def test_shortage_leaves_stock_and_ledger_unchanged(self):
        self.move(quantity=2)
        with self.assertRaises(ValidationError):
            self.move("OUT", 3)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 2)
        self.assertEqual(StockMovement.objects.count(), 1)

    def test_duplicate_submission_is_idempotent(self):
        token = uuid.uuid4()
        first = self.move(request_id=token)
        second = self.move(request_id=token)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(self.product.movements.count(), 1)
        self.assertEqual(SecurityEvent.objects.filter(event="stock_in").count(), 1)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 10)

    def test_reusing_token_with_different_data_is_rejected(self):
        token = uuid.uuid4()
        self.move(request_id=token)
        with self.assertRaises(ValidationError):
            self.move(quantity=3, request_id=token)

    def test_ledger_failure_rolls_back_balance(self):
        with patch("app.services.StockMovement.objects.create", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                self.move()
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 0)

    def test_cross_user_access_is_blocked(self):
        self.assertEqual(self.client.get(reverse("movement", args=[self.product.pk])).status_code, 200)
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("movement", args=[self.product.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("product_list")), "허브")
        with self.assertRaises(Product.DoesNotExist):
            self.move(user=self.other)

    def test_adjustment_requires_permission_and_supports_negative_delta(self):
        self.move()
        with self.assertRaises(ValidationError):
            self.move("ADJUST", -2)
        self.user.is_staff = True
        self.user.save()
        with self.assertRaises(ValidationError):
            self.move("ADJUST", -2)
        self.user.user_permissions.add(Permission.objects.get(codename="adjust_stock"))
        self.user = get_user_model().objects.get(pk=self.user.pk)
        self.move("ADJUST", -2)
        self.product.refresh_from_db()
        self.assertEqual(self.product.quantity, 8)

    def test_archive_requires_post_and_empty_stock(self):
        url = reverse("delete_product", args=[self.product.pk])
        self.assertEqual(self.client.get(url).status_code, 405)
        self.move()
        self.client.post(url)
        self.product.refresh_from_db()
        self.assertTrue(self.product.is_active)
        self.move("OUT", 10)
        self.client.post(url)
        self.product.refresh_from_db()
        self.assertFalse(self.product.is_active)
        self.assertEqual(self.product.movements.count(), 2)

    def test_anonymous_redirect_and_pages_render(self):
        for name in ["dashboard", "product_list", "history", "add_product"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("dashboard")).status_code, 302)

    def test_database_rejects_negative_stock(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Product.objects.filter(pk=self.product.pk).update(quantity=-1)

    def test_csv_neutralizes_formula_input(self):
        self.user.user_permissions.add(Permission.objects.get(codename="export_history"))
        self.move(reason="=SUM(1,2)")
        response = self.client.get(reverse("history") + "?export=csv")
        self.assertIn("'=SUM(1,2)", response.content.decode("utf-8-sig"))

