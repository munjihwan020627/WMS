from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import connections
from django.test import TransactionTestCase, skipUnlessDBFeature

from .models import Product, SecurityEvent
from .services import move_stock


class StockConcurrencyTests(TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_only_one_dispatch_can_consume_last_unit(self):
        owner = User.objects.create_user("operator")
        product = Product.objects.create(owner=owner, name="모터", price=10, quantity=1)
        ready = Barrier(2, timeout=10)

        def dispatch(_):
            try:
                user = User.objects.get(pk=owner.pk)
                ready.wait()
                move_stock(user=user, product_id=product.pk, kind="OUT", quantity=1,
                           reason="동시 출고", reference="", request_id=uuid4())
                return "ok"
            except ValidationError:
                return "rejected"
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertCountEqual(pool.map(dispatch, range(2)), ["ok", "rejected"])
        product.refresh_from_db()
        self.assertEqual(product.quantity, 0)
        self.assertEqual(product.movements.count(), 1)
        self.assertEqual(SecurityEvent.objects.filter(event="stock_out").count(), 1)
