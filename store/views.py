import logging
from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import Case, Count, Q, When
from django.db.models.deletion import ProtectedError
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django.views.generic import (
    CreateView,
    DeleteView,
    DetailView,
    ListView,
    UpdateView,
)

from .ai import AIError, ask_assistant, fallback_answer, similar_products
from .forms import CheckoutForm, ContactForm, ProductForm, RegisterForm
from .models import Category, ChatMessage, Order, OrderItem, Product

logger = logging.getLogger(__name__)

FREE_SHIPPING_FROM = Decimal("100000")
SHIPPING_FEE = Decimal("15000")


# ---------------------------------------------------------------------------
# Session cart helpers
# ---------------------------------------------------------------------------
def _get_cart(request):
    cart = request.session.get("cart", {})
    return cart if isinstance(cart, dict) else {}


def _save_cart(request, cart):
    request.session["cart"] = cart
    request.session.modified = True


def _cart_items(cart):
    """Resolve session cart to products, quantities and totals."""
    ids = []
    for key in cart:
        try:
            ids.append(int(key))
        except (TypeError, ValueError):
            continue

    products = Product.objects.select_related("category").filter(pk__in=ids)
    by_id = {product.pk: product for product in products}

    items, subtotal, count = [], Decimal("0.00"), 0
    for key, raw_quantity in cart.items():
        try:
            product = by_id[int(key)]
            quantity = max(1, int(raw_quantity))
        except (KeyError, TypeError, ValueError):
            continue
        line_total = product.current_price * quantity
        items.append(
            {
                "product": product,
                "quantity": quantity,
                "line_total": line_total,
            }
        )
        subtotal += line_total
        count += quantity

    shipping = Decimal("0.00")
    if subtotal and subtotal < FREE_SHIPPING_FROM:
        shipping = SHIPPING_FEE
    return items, subtotal, shipping, count


# ---------------------------------------------------------------------------
# Public pages
# ---------------------------------------------------------------------------
def home(request):
    featured = (
        Product.objects.select_related("category")
        .filter(is_featured=True)
        .order_by("-created_at")[:8]
    )
    if len(featured) < 4:
        featured = Product.objects.select_related("category").all()[:8]

    sale_products = (
        Product.objects.select_related("category")
        .filter(is_sale=True)
        .order_by("-created_at")[:3]
    )
    categories = Category.objects.annotate(total=Count("products"))
    hero_product = featured[0] if featured else None
    max_discount = max(
        (product.discount_percent for product in Product.objects.filter(is_sale=True)),
        default=0,
    )

    return render(
        request,
        "store/home.html",
        {
            "featured_products": featured,
            "sale_products": sale_products,
            "categories": categories,
            "hero_product": hero_product,
            "product_count": Product.objects.count(),
            "max_discount": max_discount,
        },
    )


def about(request):
    categories = Category.objects.annotate(total=Count("products"))
    return render(
        request,
        "store/about.html",
        {
            "product_count": Product.objects.count(),
            "category_count": categories.count(),
            "brand_count": Product.objects.exclude(brand="").values("brand").distinct().order_by().count(),
            "sale_count": Product.objects.filter(is_sale=True).count(),
            "categories": categories,
            "featured": Product.objects.select_related("category").filter(
                is_featured=True
            )[:3],
        },
    )


def contact(request):
    form = ContactForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            send_mail(
                subject=f"EShop — {form.cleaned_data['subject']}",
                message=(
                    f"Илгээгч: {form.cleaned_data['name']} "
                    f"<{form.cleaned_data['email']}>\n\n{form.cleaned_data['message']}"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[settings.CONTACT_EMAIL],
            )
        except Exception as exc:  # pragma: no cover - depends on mail backend
            logger.warning("Contact email failed: %s", exc)
            messages.error(
                request,
                "Мессежийг илгээж чадсангүй. Дараа дахин оролдоно уу.",
            )
        else:
            messages.success(
                request, "Баярлалаа! Мессежийг хүлээн авлаа. Бид 24 цагийн дотор хариулна."
            )
            return redirect("store:contact")
    return render(request, "store/contact.html", {"form": form})


class ShopListView(ListView):
    """Shop page with search, category filter and sorting."""

    model = Product
    template_name = "store/shop.html"
    context_object_name = "products"
    paginate_by = 8

    def get_queryset(self):
        queryset = Product.objects.select_related("category")
        query = self.request.GET.get("q", "").strip()
        category = self.request.GET.get("category", "").strip()
        sort = self.request.GET.get("sort", "new")

        if query:
            queryset = queryset.filter(
                Q(name__icontains=query)
                | Q(brand__icontains=query)
                | Q(description__icontains=query)
                | Q(category__name__icontains=query)
            )
        if category:
            queryset = queryset.filter(category__slug=category)

        if sort in ("price_asc", "price_desc"):
            payable = Case(
                When(is_sale=True, sale_price__isnull=False, then="sale_price"),
                default="price",
            )
            ordering = payable.asc() if sort == "price_asc" else payable.desc()
            queryset = queryset.order_by(ordering, "name")
        elif sort == "sale":
            queryset = queryset.filter(is_sale=True).order_by("-created_at")
        else:
            sort = "new"
            queryset = queryset.order_by("-created_at", "name")
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        params = self.request.GET.copy()
        params.pop("page", None)
        context.update(
            {
                "categories": Category.objects.annotate(total=Count("products")),
                "query": self.request.GET.get("q", "").strip(),
                "active_category": self.request.GET.get("category", "").strip(),
                "active_sort": self.request.GET.get("sort", "new"),
                "query_string": params.urlencode(),
                "result_count": self.get_queryset().count(),
            }
        )
        return context


class ProductDetailView(DetailView):
    model = Product
    template_name = "store/product_detail.html"
    context_object_name = "product"

    def get_queryset(self):
        return Product.objects.select_related("category")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.object
        try:
            recommendations = similar_products(product, limit=3)
        except Exception as exc:  # AI must never break the page
            logger.warning("Recommendations unavailable: %s", exc)
            recommendations = []
        context.update(
            {
                "recommendations": recommendations,
                "quantity_options": range(1, min(max(product.stock, 1), 10) + 1),
            }
        )
        return context


# ---------------------------------------------------------------------------
# Cart & checkout
# ---------------------------------------------------------------------------
def cart_detail(request):
    items, subtotal, shipping, count = _cart_items(_get_cart(request))
    return render(
        request,
        "store/cart.html",
        {
            "items": items,
            "subtotal": subtotal,
            "shipping": shipping,
            "grand_total": subtotal + shipping,
            "cart_count": count,
            "count": count,
            "free_shipping_left": max(Decimal("0"), FREE_SHIPPING_FROM - subtotal),
            "progress_percent": (
                min(100, int(subtotal / FREE_SHIPPING_FROM * 100)) if subtotal else 0
            ),
        },
    )


@require_POST
def cart_add(request, pk):
    product = get_object_or_404(Product, pk=pk)
    if not product.in_stock:
        messages.error(request, f"«{product.name}» одоогоор үлдэгдэлгүй байна.")
        return redirect(product.get_absolute_url())

    try:
        quantity = max(1, int(request.POST.get("quantity", 1)))
    except (TypeError, ValueError):
        quantity = 1

    cart = _get_cart(request)
    current = int(cart.get(str(product.pk), 0))
    new_quantity = min(current + quantity, product.stock)
    cart[str(product.pk)] = new_quantity
    _save_cart(request, cart)
    messages.success(
        request, f"«{product.name}» сагсанд нэмэгдлээ ({new_quantity} ширхэг)."
    )

    next_url = request.POST.get("next", "")
    if next_url and url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return redirect(next_url)
    return redirect("store:cart")


@require_POST
def cart_update(request, pk):
    product = get_object_or_404(Product, pk=pk)
    cart = _get_cart(request)
    key = str(product.pk)

    try:
        quantity = int(request.POST.get("quantity", 1))
    except (TypeError, ValueError):
        quantity = 1

    if quantity <= 0:
        cart.pop(key, None)
        messages.info(request, f"«{product.name}» сагснаас хасагдлаа.")
    else:
        if quantity > product.stock:
            quantity = product.stock
            messages.warning(
                request,
                f"«{product.name}»-ийн үлдэгдэл {product.stock} ширхэг байна.",
            )
        cart[key] = quantity
        messages.success(request, "Сагс шинэчлэгдлээ.")
    _save_cart(request, cart)
    return redirect("store:cart")


@require_POST
def cart_remove(request, pk):
    product = get_object_or_404(Product, pk=pk)
    cart = _get_cart(request)
    if cart.pop(str(product.pk), None) is not None:
        _save_cart(request, cart)
        messages.info(request, f"«{product.name}» сагснаас хасагдлаа.")
    return redirect("store:cart")


class StockError(Exception):
    pass


@login_required
def checkout(request):
    cart = _get_cart(request)
    items, subtotal, shipping, count = _cart_items(cart)
    if not items:
        messages.info(request, "Сагс хоосон байна. Эхлээд бүтээгдэхүүн сонгоно уу.")
        return redirect("store:shop")

    initial = {
        "full_name": request.user.get_full_name() or request.user.username,
        "email": request.user.email,
    }
    form = CheckoutForm(request.POST or None, initial=initial)

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                order = form.save(commit=False)
                order.user = request.user
                order.shipping = shipping
                order.save()

                for item in items:
                    product = Product.objects.select_for_update().get(
                        pk=item["product"].pk
                    )
                    if item["quantity"] > product.stock:
                        raise StockError(
                            f"«{product.name}»-ийн үлдэгдэл хүрэлцэхгүй байна "
                            f"(үлдсэн {product.stock} ширхэг)."
                        )
                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=item["quantity"],
                        unit_price=product.current_price,
                    )
                    product.stock -= item["quantity"]
                    product.save(update_fields=["stock", "updated_at"])
        except StockError as exc:
            messages.error(request, str(exc))
        except Exception as exc:  # pragma: no cover - defensive
            logger.exception("Checkout failed: %s", exc)
            messages.error(
                request, "Захиалгыг бүртгэж чадсангүй. Дараа дахин оролдоно уу."
            )
        else:
            _save_cart(request, {})
            messages.success(
                request,
                f"Захиалга {order.number} амжилттай бүртгэгдлээ. Баярлалаа!",
            )
            return redirect("store:order_detail", pk=order.pk)

    return render(
        request,
        "store/checkout.html",
        {
            "form": form,
            "items": items,
            "subtotal": subtotal,
            "shipping": shipping,
            "grand_total": subtotal + shipping,
            "count": count,
        },
    )


class OrderListView(LoginRequiredMixin, ListView):
    model = Order
    template_name = "store/orders.html"
    context_object_name = "orders"
    paginate_by = 10

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .prefetch_related("items__product")
            .order_by("-created_at")
        )


class OrderDetailView(LoginRequiredMixin, DetailView):
    model = Order
    template_name = "store/order_detail.html"
    context_object_name = "order"

    def get_queryset(self):
        queryset = Order.objects.prefetch_related("items__product")
        if self.request.user.is_staff:
            return queryset
        return queryset.filter(user=self.request.user)


# ---------------------------------------------------------------------------
# AI assistant
# ---------------------------------------------------------------------------
SUGGESTED_PROMPTS = [
    "Ямар утаснууд хямдарсан бэ?",
    "Ухаалаг цагнуудын үнэ хэд вэ?",
    "Ямар зөөврийн компьютер байна вэ?",
    "Чихэвчнүүдийг үнээр нь жагсааж өгөөч.",
]


def _session_key(request):
    if not request.session.session_key:
        request.session.create()
    return request.session.session_key


def assistant(request):
    session_key = _session_key(request)
    history = list(
        ChatMessage.objects.filter(session_key=session_key).order_by("created_at")
    )

    if request.method == "POST":
        message = (request.POST.get("message") or "").strip()
        if not message:
            messages.error(request, "Асуултаа бичнэ үү.")
            return redirect("store:assistant")
        if len(message) > 500:
            messages.error(request, "Асуулт 500 тэмдэгтээс бага байх ёстой.")
            return redirect("store:assistant")

        prior_history = history[-6:]
        ChatMessage.objects.create(
            session_key=session_key,
            user=request.user if request.user.is_authenticated else None,
            role=ChatMessage.ROLE_USER,
            content=message,
        )

        source = "api"
        try:
            reply = ask_assistant(message, prior_history)
        except AIError as exc:
            logger.info("AI fallback used: %s", exc)
            reply = fallback_answer(message)
            source = "fallback"
        except Exception as exc:  # catch everything: the chat must keep working
            logger.exception("Unexpected AI failure: %s", exc)
            reply = fallback_answer(message)
            source = "fallback"

        ChatMessage.objects.create(
            session_key=session_key,
            user=request.user if request.user.is_authenticated else None,
            role=ChatMessage.ROLE_ASSISTANT,
            content=reply,
            source=source,
        )
        return redirect("store:assistant")

    return render(
        request,
        "store/assistant.html",
        {
            "messages_list": history[-50:],
            "suggested_prompts": SUGGESTED_PROMPTS,
            "ai_enabled": bool(settings.AI_API_KEY),
            "ai_model": settings.AI_MODEL,
        },
    )


@require_POST
def assistant_clear(request):
    session_key = _session_key(request)
    ChatMessage.objects.filter(session_key=session_key).delete()
    messages.info(request, "Чатны түүх цэвэрлэгдлээ.")
    return redirect("store:assistant")


# ---------------------------------------------------------------------------
# Authentication
# ---------------------------------------------------------------------------
def register(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(
            request,
            f"Тавтай морил, {user.first_name or user.username}! Бүртгэл амжилттай үүслээ.",
        )
        return redirect("store:home")
    return render(request, "registration/register.html", {"form": form})


# ---------------------------------------------------------------------------
# Staff-only product CRUD
# ---------------------------------------------------------------------------
class StaffRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    # Anonymous visitors are redirected to login; signed-in non-staff get 403.
    raise_exception = False

    def test_func(self):
        return self.request.user.is_authenticated and self.request.user.is_staff

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            raise PermissionDenied("Зөвхөн ажилтан бүтээгдэхүүн удирдах эрхтэй.")
        return super().handle_no_permission()


class ProductCreateView(StaffRequiredMixin, CreateView):
    model = Product
    form_class = ProductForm
    template_name = "store/product_form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"«{self.object.name}» бүтээгдэхүүн нэмэгдлээ.")
        return response


class ProductUpdateView(StaffRequiredMixin, UpdateView):
    model = Product
    form_class = ProductForm
    template_name = "store/product_form.html"

    def form_valid(self, form):
        response = super().form_valid(form)
        messages.success(self.request, f"«{self.object.name}» шинэчлэгдлээ.")
        return response


class ProductDeleteView(StaffRequiredMixin, DeleteView):
    model = Product
    template_name = "store/product_confirm_delete.html"
    success_url = reverse_lazy("store:shop")

    def form_valid(self, form):
        name = self.object.name
        try:
            response = super().form_valid(form)
        except ProtectedError:
            messages.error(
                self.request,
                f"«{name}» захиалгын түүхэнд байгаа тул устгах боломжгүй. "
                "Үлдэгдлийг 0 болгож, каталогт үлдээгээрэй.",
            )
            return redirect(self.object.get_absolute_url())
        messages.info(self.request, f"«{name}» бүтээгдэхүүн устгагдлаа.")
        return response


# ---------------------------------------------------------------------------
# Error handler
# ---------------------------------------------------------------------------
def page_not_found(request, exception=None):
    return render(request, "404.html", status=404)
