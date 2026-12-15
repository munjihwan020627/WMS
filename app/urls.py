from django.urls import path
from django.shortcuts import redirect
from . import views

urlpatterns = [
    path("security/", views.security, name="security"),
    path("", views.dashboard, name="dashboard"),
    path("main", lambda request: redirect("dashboard")),
    path("blog", lambda request: redirect("dashboard")),
    path("login", lambda request: redirect("login")),
    path("products/", views.product_list, name="product_list"),
    path("add/product/", views.product_form, name="add_product"),
    path("products/<int:pk>/edit/", views.product_form, name="edit_product"),
    path("products/<int:pk>/stock/", views.movement_form, name="movement"),
    path("products/delete/<int:pk>/", views.delete_product, name="delete_product"),
    path("history/", views.history, name="history"),
]

