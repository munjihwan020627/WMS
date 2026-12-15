import csv
import uuid
from datetime import timedelta

from django.contrib.auth.decorators import permission_required
from django.db import transaction
from django.utils import timezone
from .audit import record
from .models import SecurityEvent
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import F, Q, Sum, DecimalField, ExpressionWrapper
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from .forms import ProductForm, MovementForm
from .models import StockMovement
from .services import move_stock, visible_products


@login_required
def dashboard(request):
    products = visible_products(request.user).filter(is_active=True)
    movements = StockMovement.objects.filter(product__in=visible_products(request.user)).select_related("product", "actor")
    value = products.aggregate(total=Sum(ExpressionWrapper(F("quantity") * F("price"), output_field=DecimalField())))["total"] or 0
    return render(request, "dashboard.html", {"product_count": products.count(),
        "units": products.aggregate(total=Sum("quantity"))["total"] or 0, "value": value,
        "low_count": products.filter(quantity__lte=F("reorder_point")).count(), "movements": movements[:8]})


@login_required
def product_list(request):
    products = visible_products(request.user).filter(is_active=True).order_by("name", "id")
    q = request.GET.get("q", "").strip()[:100]
    if q:
        products = products.filter(Q(name__icontains=q) | Q(location__icontains=q))
    low = request.GET.get("low") == "1"
    if low:
        products = products.filter(quantity__lte=F("reorder_point"))
    return render(request, "product_list.html", {"page_obj": Paginator(products, 20).get_page(request.GET.get("page")), "q": q, "low": low})


@login_required
@transaction.atomic
def product_form(request, pk=None):
    product = get_object_or_404(visible_products(request.user), pk=pk, is_active=True) if pk else None
    form = ProductForm(request.POST if request.method == "POST" else None, request.FILES or None, instance=product)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        if not product:
            obj.owner = request.user
        if product:
            obj.save(update_fields=list(form.fields))
        else:
            obj.save()
        record("product_updated" if product else "product_created", request.user, obj.pk)
        messages.success(request, "상품 정보를 저장했습니다. 재고는 입출고에서 변경해 주세요.")
        return redirect("product_list")
    return render(request, "form.html", {"form": form, "title": "상품 수정" if pk else "상품 등록"})


@login_required
def movement_form(request, pk):
    product = get_object_or_404(visible_products(request.user), pk=pk, is_active=True)
    if request.method == "POST" and request.POST.get("kind") == "ADJUST" and not request.user.has_perm("app.adjust_stock"):
        return HttpResponse("실사 조정 권한이 필요합니다.", status=403)
    form = MovementForm(request.POST if request.method == "POST" else None, user=request.user, initial={"request_id": uuid.uuid4()})
    if request.method == "POST" and form.is_valid():
        try:
            move_stock(user=request.user, product_id=pk, **form.cleaned_data)
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, "재고 처리를 완료했습니다.")
            return redirect("history")
    return render(request, "form.html", {"form": form, "title": f"{product.name} · 입출고 (현재 {product.quantity}개)"})


@login_required
@require_POST
@transaction.atomic
def delete_product(request, pk):
    product = get_object_or_404(visible_products(request.user), pk=pk, is_active=True)
    archived = visible_products(request.user).filter(pk=pk, is_active=True, quantity=0).update(is_active=False)
    if not archived:
        messages.error(request, "재고가 남은 상품은 보관 종료할 수 없습니다.")
    else:
        record("product_archived", request.user, pk)
        messages.success(request, "상품 보관을 종료했습니다. 변경 이력은 보존됩니다.")
    return redirect("product_list")


@login_required
def history(request):
    movements = StockMovement.objects.filter(product__in=visible_products(request.user)).select_related("product", "actor")
    kind = request.GET.get("kind", "")
    if kind in StockMovement.Kind.values:
        movements = movements.filter(kind=kind)
    if request.GET.get("export") == "csv":
        if not request.user.has_perm("app.export_history"):
            return HttpResponse("반출 권한이 필요합니다.", status=403)
        response = HttpResponse(content_type="text/csv; charset=utf-8-sig")
        response["Content-Disposition"] = 'attachment; filename="stock-history.csv"'
        response.write("\ufeff")
        writer = csv.writer(response)
        writer.writerow(["처리시각", "상품", "유형", "증감", "처리후재고", "담당자", "사유", "전표"])
        def safe(value):
            value = str(value)
            return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r", "\n")) else value
        for m in movements.iterator():
            writer.writerow([m.created_at.isoformat(), safe(m.product.name), m.get_kind_display(), m.delta,
                             m.balance_after, safe(m.actor.username), safe(m.reason), safe(m.reference)])
        record("csv_generated", request.user)
        return response
    return render(request, "history.html", {"page_obj": Paginator(movements, 30).get_page(request.GET.get("page")), "kind": kind})


@login_required
@permission_required("app.view_securityevent", raise_exception=True)
def security(request):
    recent = SecurityEvent.objects.filter(created_at__gte=timezone.now() - timedelta(minutes=5))
    failures = recent.filter(event="login_failed").count()
    denied = recent.filter(event="access_denied").count()
    events = SecurityEvent.objects.all()
    if request.GET.get("alerts") == "1":
        events = events.filter(event__in=["login_failed", "access_denied", "product_unavailable"])
    return render(request, "security.html", {
        "failures": failures, "denied": denied, "exports": recent.filter(event="csv_generated").count(),
        "page_obj": Paginator(events, 25).get_page(request.GET.get("page")),
    })
