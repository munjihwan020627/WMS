from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from .models import Product, StockMovement
from .audit import record


def visible_products(user):
    qs = Product.objects.all()
    return qs if user.has_perm("app.manage_all_stock") else qs.filter(owner=user)


@transaction.atomic
def move_stock(*, user, product_id, kind, quantity, reason, reference, request_id):
    """조건부 UPDATE와 원장 INSERT를 같은 트랜잭션으로 처리한다."""
    if kind not in StockMovement.Kind.values or quantity == 0 or (kind != StockMovement.Kind.ADJUST and quantity < 0) or not reason.strip():
        raise ValidationError("유형, 양수 수량, 변경 사유를 확인해 주세요.")
    if kind == StockMovement.Kind.ADJUST and not user.has_perm("app.adjust_stock"):
        raise ValidationError("실사 조정 권한이 필요합니다.")
    product = visible_products(user).select_for_update().get(pk=product_id, is_active=True)
    existing = StockMovement.objects.filter(request_id=request_id).first()
    if existing:
        expected_delta = -quantity if kind == StockMovement.Kind.OUT else quantity
        if (existing.actor_id, existing.product_id, existing.kind, existing.delta,
            existing.reason, existing.reference) != (user.pk, product.pk, kind, expected_delta, reason.strip(), reference.strip()):
            raise ValidationError("이미 사용된 요청입니다. 새 양식을 열어 주세요.")
        return existing
    # 실사 조정은 부족분/초과분을 각각 입고/출고 대신 부호가 있는 delta로 처리한다.
    delta = -quantity if kind == StockMovement.Kind.OUT else quantity
    changed = Product.objects.filter(pk=product.pk, is_active=True, quantity__gte=max(0, -delta)).update(quantity=F("quantity") + delta)
    if not changed:
        raise ValidationError("현재 재고보다 많은 수량을 출고할 수 없습니다.")
    product.refresh_from_db()
    movement = StockMovement.objects.create(product=product, actor=user, kind=kind, delta=delta,
        balance_after=product.quantity, reason=reason.strip(), reference=reference.strip(), request_id=request_id)
    record("stock_" + kind.lower(), user, movement.pk)
    return movement
