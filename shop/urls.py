from django.urls import path
from . import views

app_name = "shop"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("product/<slug:slug>/", views.ProductDetailView.as_view(), name="product_detail"),

    path("cart/", views.CartView.as_view(), name="cart"),
    path("cart/change/<int:product_id>/", views.cart_change, name="cart_change"),

    path("api/cart/add/", views.add_to_cart_api, name="api_add_to_cart"),
    path("api/cart/count/", views.cart_count_api, name="api_cart_count"),

    path("category/<slug:slug>/", views.CategoryView.as_view(), name="category"),
    path("api/products/", views.products_api, name="api_products"),

    path("checkout/", views.CheckoutView.as_view(), name="checkout"),
    path("success/", views.success_page, name="success"),

    path("api/cart/ajax-update/", views.ajax_update_cart, name="api_ajax_update_cart"),
    path("about/", views.AboutView.as_view(), name="about"),

]
