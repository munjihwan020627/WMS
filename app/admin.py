from django.contrib import admin
from .models import Product, StockMovement, Order

@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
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
    list_display = ("created_at", "product", "kind", "delta", "balance_after", "actor")
    def has_add_permission(self, request):
        return False
    def has_change_permission(self, request, obj=None):
        return False
    def has_delete_permission(self, request, obj=None):
        return False

admin.site.register(Order)
