from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models


class Product(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    quantity = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0)])
    description = models.TextField(blank=True)
    image = models.ImageField(upload_to="products/", blank=True, null=True)
    reorder_point = models.PositiveIntegerField(default=5)
    location = models.CharField(max_length=50, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        permissions = [("manage_all_stock", "전체 창고 운영"), ("adjust_stock", "실사 조정"),
                       ("export_history", "입출고 CSV 반출")]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gte=0), name="product_quantity_nonnegative"),
            models.CheckConstraint(condition=models.Q(price__gte=0), name="product_price_nonnegative"),
        ]

    def __str__(self):
        return self.name


class StockMovement(models.Model):
    class Kind(models.TextChoices):
        IN = "IN", "입고"
        OUT = "OUT", "출고"
        ADJUST = "ADJUST", "실사 조정"

    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="movements")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    kind = models.CharField(max_length=6, choices=Kind.choices)
    delta = models.IntegerField()
    balance_after = models.PositiveIntegerField()
    reason = models.CharField(max_length=200)
    reference = models.CharField(max_length=80, blank=True)
    request_id = models.UUIDField(unique=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.CheckConstraint(condition=~models.Q(delta=0), name="movement_delta_nonzero")]


# 기존 주문 데이터와 관계를 보존한다. 주문 처리는 이번 개선 범위에 포함하지 않는다.
class Order(models.Model):
    customer = models.CharField(max_length=200)
    order_date = models.DateTimeField(auto_now_add=True)
    products = models.ManyToManyField(Product)
    total_amount = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"Order #{self.id} by {self.customer}"

class SecurityEvent(models.Model):
    """Keep actor IDs as snapshots, without credentials or request bodies."""
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    actor_id = models.PositiveBigIntegerField(null=True)
    event = models.CharField(max_length=40, db_index=True)
    target_id = models.PositiveBigIntegerField(null=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        default_permissions = ("view",)
