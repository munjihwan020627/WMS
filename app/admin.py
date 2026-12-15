from django.contrib import admin
from .models import Product, StockMovement, Order

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    def get_queryset(self, request):
        from .services import visible_products
        return visible_products(request.user)

    def has_change_permission(self, request, obj=None):
        return request.user.has_perm("app.manage_all_stock") and super().has_change_permission(request, obj)

    def has_add_permission(self, request):
        return request.user.has_perm("app.manage_all_stock") and super().has_add_permission(request)

    list_display = ("id", "name", "owner", "quantity", "location", "is_active")
    readonly_fields = ("quantity", "is_active")
    list_filter = ("is_active", "owner")

    def save_model(self, request, obj, form, change):
        if change:
            obj.save(update_fields=["name", "owner", "price", "description", "image", "reorder_point", "location"])
        else:
            obj.save()

    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(StockMovement)
class MovementAdmin(admin.ModelAdmin):
    def get_queryset(self, request):
        from .services import visible_products
        return super().get_queryset(request).filter(product__in=visible_products(request.user))

    list_display = ("created_at", "product", "kind", "delta", "balance_after", "actor")
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    def has_module_permission(self, request):
        return request.user.is_superuser

    def get_model_perms(self, request):
        return super().get_model_perms(request) if request.user.is_superuser else {}

    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser

    has_change_permission = has_delete_permission = has_view_permission

    def has_add_permission(self, request):
        return request.user.is_superuser
