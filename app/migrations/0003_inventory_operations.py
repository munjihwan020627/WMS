from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.core.validators


def validate_legacy(apps, schema_editor):
    Product = apps.get_model("app", "Product")
    if Product.objects.filter(models.Q(quantity__lt=0) | models.Q(price__lt=0)).exists():
        raise RuntimeError("기존 상품의 음수 재고/단가를 검토한 후 마이그레이션을 다시 실행해 주세요.")


class Migration(migrations.Migration):
    dependencies = [("app", "0002_product_image_product_quantity_alter_product_name"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.RunPython(validate_legacy, migrations.RunPython.noop),
        migrations.AddField(model_name="product", name="owner", field=models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
        migrations.AddField(model_name="product", name="reorder_point", field=models.PositiveIntegerField(default=5)),
        migrations.AddField(model_name="product", name="location", field=models.CharField(blank=True, max_length=50)),
        migrations.AddField(model_name="product", name="is_active", field=models.BooleanField(default=True)),
        migrations.AlterField(model_name="product", name="quantity", field=models.IntegerField(default=0, validators=[django.core.validators.MinValueValidator(0)])),
        migrations.AlterField(model_name="product", name="price", field=models.DecimalField(max_digits=10, decimal_places=2, validators=[django.core.validators.MinValueValidator(0)])),
        migrations.AddConstraint(model_name="product", constraint=models.CheckConstraint(condition=models.Q(quantity__gte=0), name="product_quantity_nonnegative")),
        migrations.AddConstraint(model_name="product", constraint=models.CheckConstraint(condition=models.Q(price__gte=0), name="product_price_nonnegative")),
        migrations.CreateModel(name="StockMovement", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("kind", models.CharField(choices=[("IN", "입고"), ("OUT", "출고"), ("ADJUST", "실사 조정")], max_length=6)),
            ("delta", models.IntegerField()), ("balance_after", models.PositiveIntegerField()),
            ("reason", models.CharField(max_length=200)), ("reference", models.CharField(blank=True, max_length=80)),
            ("request_id", models.UUIDField(unique=True)), ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
            ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
            ("product", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="movements", to="app.product")),
        ], options={"ordering": ["-created_at", "-id"], "constraints": [models.CheckConstraint(condition=~models.Q(delta=0), name="movement_delta_nonzero")]}),
    ]
