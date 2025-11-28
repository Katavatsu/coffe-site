from django.views import generic
from django.shortcuts import get_object_or_404, redirect, render
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from .models import Product, Category, Order, OrderItem
from .forms import OrderForm

from django.template.loader import render_to_string

import json


# ===== ХЕЛПЕРЫ =====================================================

def _recalc_cart(cart):
    """
    cart: dict { product_id(str): {"name": str, "price": float, "qty": int} }
    """
    total = sum(float(i["price"]) * int(i["qty"]) for i in cart.values())
    count = sum(int(i["qty"]) for i in cart.values())
    return total, count


# ===== ВИТРИНА / КАТЕГОРИИ =========================================

class HomeView(generic.ListView):
    model = Product
    template_name = "shop/home.html"
    context_object_name = "products"

    def get_queryset(self):
        qs = Product.objects.filter(is_active=True)

        # фильтр по категории
        category_slug = self.request.GET.get("category")
        if category_slug:
            qs = qs.filter(category__slug=category_slug)

        # сортировка
        sort = self.request.GET.get("sort")
        if sort == "price_asc":
            qs = qs.order_by("price")
        elif sort == "price_desc":
            qs = qs.order_by("-price")
        elif sort == "new":
            qs = qs.order_by("-created_at")

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["categories"] = Category.objects.all()
        context["active_category"] = self.request.GET.get("category", "")
        context["sort"] = self.request.GET.get("sort", "")
        return context


class ProductDetailView(generic.DetailView):
    model = Product
    template_name = "shop/product_detail.html"
    context_object_name = "product"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.get_object()

        # похожие товары по категории
        context["related"] = Product.objects.filter(
            category=product.category,
            is_active=True
        ).exclude(id=product.id)[:4]

        return context


class CategoryView(generic.ListView):
    model = Product
    template_name = "shop/category.html"
    context_object_name = "products"

    def get_queryset(self):
        self.category = get_object_or_404(Category, slug=self.kwargs["slug"])
        qs = Product.objects.filter(category=self.category, is_active=True)

        sort = self.request.GET.get("sort")

        if sort == "price_asc":
            qs = qs.order_by("price")
        elif sort == "price_desc":
            qs = qs.order_by("-price")
        elif sort == "new":
            qs = qs.order_by("-created_at")

        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["category"] = self.category
        context["sort"] = self.request.GET.get("sort", "")
        return context


def products_api(request):
    """
    AJAX-подгрузка списка товаров (если где-то используешь).
    """
    qs = Product.objects.filter(is_active=True)

    category_slug = request.GET.get("category")
    if category_slug:
        qs = qs.filter(category__slug=category_slug)

    sort = request.GET.get("sort")
    if sort == "price_asc":
        qs = qs.order_by("price")
    elif sort == "price_desc":
        qs = qs.order_by("-price")
    elif sort == "new":
        qs = qs.order_by("-created_at")

    html = render_to_string("shop/_products_list.html", {"products": qs}, request=request)
    return JsonResponse({"html": html})


# ===== КОРЗИНА =====================================================

class CartView(generic.TemplateView):
    template_name = "shop/cart.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)

        cart = self.request.session.get("cart", {})

        cart_items = []
        for product_id, item in cart.items():
            price = float(item["price"])
            qty = int(item["qty"])
            line_total = price * qty

            cart_items.append({
                "id": int(product_id),
                "name": item["name"],
                "price": price,
                "qty": qty,
                "line_total": line_total,
                "image": item.get("image", ""),
            })

        context["cart_items"] = cart_items
        context["cart_total"] = sum(i["line_total"] for i in cart_items)

        return context


@require_POST
def cart_change(request, product_id):
    """
    Простое изменение корзины:
    action = plus | minus | remove
    """
    action = request.POST.get("action")
    cart = request.session.get("cart", {})
    key = str(product_id)

    if key in cart:
        if action == "plus":
            cart[key]["qty"] = int(cart[key].get("qty", 0)) + 1
        elif action == "minus":
            cart[key]["qty"] = int(cart[key].get("qty", 0)) - 1
            if cart[key]["qty"] <= 0:
                del cart[key]
        elif action == "remove":
            del cart[key]

    request.session["cart"] = cart
    request.session.modified = True
    return redirect("shop:cart")


def add_to_cart_api(request):
    """
    API для кнопки 'В корзину' (home/product_detail).
    Ждёт POST c product_id и quantity, возвращает JSON с новым счётчиком.
    """
    if request.method != "POST":
        return JsonResponse({"error": "POST required"}, status=400)

    product_id = request.POST.get("product_id")
    qty = int(request.POST.get("quantity", 1) or 1)

    product = get_object_or_404(Product, pk=product_id)

    cart = request.session.get("cart", {})

    key = str(product.id)
    item = cart.get(key, {
        "name": product.name,
        "price": float(product.price),
        "qty": 0,
        "image": product.image.url if getattr(product, "image", None) else "",
    })

    # увеличиваем количество
    item["qty"] = int(item.get("qty", 0)) + qty
    # на всякий случай обновляем картинку, если её добавили позже
    if getattr(product, "image", None):
        item["image"] = product.image.url

    cart[key] = item
    request.session["cart"] = cart
    request.session.modified = True

    return JsonResponse({"ok": True, "cart_count": sum(i["qty"] for i in cart.values())})

@require_POST
def ajax_update_cart(request):
    data = json.loads(request.body)
    product_id = str(data.get("id"))
    action = data.get("action")

    cart = request.session.get("cart", {})

    if product_id not in cart:
        return JsonResponse({"error": "not found"}, status=404)

    item = cart[product_id]

    # змінюємо кількість
    if action == "plus":
        item["qty"] += 1
    elif action == "minus":
        item["qty"] -= 1
    elif action == "remove":
        item["qty"] = 0

    removed = False

    if item["qty"] <= 0:
        removed = True
        del cart[product_id]
    else:
        cart[product_id] = item

    request.session["cart"] = cart
    request.session.modified = True

    # підрахунки
    total = sum(float(i["price"]) * int(i["qty"]) for i in cart.values())
    count = sum(int(i["qty"]) for i in cart.values())

    return JsonResponse({
        "success": True,
        "removed": removed,
        "quantity": item["qty"] if not removed else 0,
        "cart_total": total,
        "cart_count": count,
    })

def cart_count_api(request):
    cart = request.session.get("cart", {})
    _, count = _recalc_cart(cart)
    return JsonResponse({"count": count})


# ===== ОФОРМЛЕНИЕ ЗАКАЗА ===========================================

class CheckoutView(generic.FormView):
    template_name = "shop/checkout.html"
    form_class = OrderForm
    success_url = "/success/"

    def form_valid(self, form):
        cart = self.request.session.get("cart", {})

        if not cart:
            return redirect("/cart/")

        order = Order.objects.create(
            name=form.cleaned_data["name"],
            phone=form.cleaned_data["phone"],
            email=form.cleaned_data["email"],
            comment=form.cleaned_data["comment"],
        )

        for item in cart.values():
            OrderItem.objects.create(
                order=order,
                product_name=item["name"],
                price=float(item["price"]),
                qty=int(item["qty"]),
            )

        # очищаем корзину после оформления
        self.request.session["cart"] = {}
        self.request.session.modified = True

        return super().form_valid(form)


def success_page(request):
    return render(request, "shop/success.html")
class AboutView(generic.TemplateView):
    template_name = "shop/about.html"

