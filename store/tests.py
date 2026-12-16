"""Automated tests for the EShop storefront.

Run with:  .venv/bin/python manage.py test
Covers models, catalogue browsing, search/filter/sort, session cart, checkout,
authentication, AI fallback, staff CRUD permissions, contact form and 404.
"""

from decimal import Decimal
from unittest import mock

from django.contrib.auth.models import User
from django.core import mail
from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings
from django.urls import reverse

from .ai import AIError, fallback_answer
from .models import Category, ChatMessage, Order, OrderItem, Product


class CatalogueDataMixin:
    @classmethod
    def setUpTestData(cls):
        cls.phones = Category.objects.create(
            name="Утас", slug="phones", icon="bi-phone"
        )
        cls.audio = Category.objects.create(
            name="Аудио", slug="audio", icon="bi-headphones"
        )
        cls.phone = Product.objects.create(
            category=cls.phones,
            name="Samsung Galaxy S25 Ultra",
            brand="Samsung",
            description="Тэргүүлэх зэрэглэлийн ухаалаг утас, 200MP камер.",
            price=Decimal("3000000"),
            sale_price=Decimal("2700000"),
            is_sale=True,
            stock=5,
            is_featured=True,
        )
        cls.headphones = Product.objects.create(
            category=cls.audio,
            name="Sony WH-1000XM6",
            brand="Sony",
            description="Чимээ тусгаарлагч чихэвч, 40 цагийн батарей.",
            price=Decimal("899000"),
            stock=8,
        )
        cls.cheap_headphones = Product.objects.create(
            category=cls.audio,
            name="JBL Tune 520BT",
            brand="JBL",
            description="Хямд өртөгтэй утасгүй чихэвч.",
            price=Decimal("129000"),
            stock=0,
        )


class ModelTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Компьютер", slug="computers")

    def test_slug_is_generated_and_kept_unique(self):
        first = Product.objects.create(
            category=self.category,
            name="MacBook Air M4",
            description="Хөнгөн ноутбук.",
            price=Decimal("4500000"),
            stock=3,
        )
        second = Product.objects.create(
            category=self.category,
            name="MacBook Air M4",
            description="Хоёр дахь бүртгэл.",
            price=Decimal("4600000"),
            stock=1,
        )
        self.assertEqual(first.slug, "macbook-air-m4")
        self.assertEqual(second.slug, "macbook-air-m4-2")

    def test_discount_properties(self):
        product = Product.objects.create(
            category=self.category,
            name="Хямдралтай бүтээгдэхүүн",
            description="Туршилт.",
            price=Decimal("100000"),
            sale_price=Decimal("80000"),
            is_sale=True,
            stock=2,
        )
        self.assertEqual(product.current_price, Decimal("80000"))
        self.assertEqual(product.discount_percent, 20)
        self.assertEqual(product.saving, Decimal("20000"))
        self.assertTrue(product.in_stock)

    def test_sale_price_must_be_lower_than_price(self):
        product = Product(
            category=self.category,
            name="Буруу хямдрал",
            description="Туршилт.",
            price=Decimal("50000"),
            sale_price=Decimal("60000"),
            is_sale=True,
            stock=1,
        )
        with self.assertRaises(ValidationError):
            product.full_clean()

    def test_order_totals_number_and_item_count(self):
        product = Product.objects.create(
            category=self.category,
            name="ThinkPad X1",
            description="Бизнес ноутбук.",
            price=Decimal("2500000"),
            stock=4,
        )
        order = Order.objects.create(
            full_name="Бат-Эрдэнэ Дорж",
            email="bat@example.com",
            phone="88001234",
            address="Улаанбаатар",
            shipping=Decimal("15000"),
        )
        OrderItem.objects.create(
            order=order, product=product, quantity=2, unit_price=product.price
        )
        self.assertEqual(order.total, Decimal("5000000"))
        self.assertEqual(order.grand_total, Decimal("5015000"))
        self.assertEqual(order.item_count, 2)
        self.assertEqual(order.number, f"ES-{order.pk:05d}")

    def test_category_absolute_url_points_to_filtered_shop(self):
        self.assertEqual(
            self.category.get_absolute_url(), reverse("store:shop") + "?category=computers"
        )


class PublicPageTests(CatalogueDataMixin, TestCase):
    def test_home_renders_catalogue(self):
        response = self.client.get(reverse("store:home"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "store/home.html")
        self.assertContains(response, self.phone.name)
        self.assertContains(response, "₮")

    def test_shop_lists_products_with_categories(self):
        response = self.client.get(reverse("store:shop"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["result_count"], 3)
        self.assertContains(response, self.headphones.name)

    def test_search_matches_name_and_brand(self):
        response = self.client.get(reverse("store:shop"), {"q": "sony"})
        products = list(response.context["products"])
        self.assertEqual([p.pk for p in products], [self.headphones.pk])

    def test_category_filter(self):
        response = self.client.get(reverse("store:shop"), {"category": "audio"})
        names = {p.name for p in response.context["products"]}
        self.assertEqual(names, {self.headphones.name, self.cheap_headphones.name})

    def test_price_sorting(self):
        response = self.client.get(reverse("store:shop"), {"sort": "price_asc"})
        prices = [p.price for p in response.context["products"]]
        self.assertEqual(prices, sorted(prices))

    def test_product_detail_and_unknown_slug(self):
        response = self.client.get(self.phone.get_absolute_url())
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Samsung Galaxy S25 Ultra")
        self.assertEqual(
            self.client.get("/shop/does-not-exist/").status_code, 404
        )

    @override_settings(DEBUG=False, ALLOWED_HOSTS=["testserver"])
    def test_custom_404_page_is_rendered(self):
        response = self.client.get("/this-page-does-not-exist/")
        self.assertEqual(response.status_code, 404)
        self.assertContains(response, "Хуудас олдсонгүй", status_code=404)
        self.assertTemplateUsed(response, "404.html")


class CartTests(CatalogueDataMixin, TestCase):
    def test_add_product_stores_quantity_in_session(self):
        response = self.client.post(
            reverse("store:cart_add", args=[self.phone.pk]), {"quantity": 2}
        )
        self.assertRedirects(response, reverse("store:cart"))
        self.assertEqual(self.client.session["cart"][str(self.phone.pk)], 2)

    def test_quantity_cannot_exceed_stock(self):
        self.client.post(
            reverse("store:cart_add", args=[self.phone.pk]), {"quantity": 9}
        )
        self.assertEqual(self.client.session["cart"][str(self.phone.pk)], 5)

    def test_out_of_stock_product_is_not_added(self):
        response = self.client.post(
            reverse("store:cart_add", args=[self.cheap_headphones.pk]), {"quantity": 1}
        )
        self.assertRedirects(response, self.cheap_headphones.get_absolute_url())
        self.assertNotIn("cart", self.client.session)

    def test_update_and_remove(self):
        self.client.post(
            reverse("store:cart_add", args=[self.phone.pk]), {"quantity": 1}
        )
        self.client.post(
            reverse("store:cart_update", args=[self.phone.pk]), {"quantity": 3}
        )
        self.assertEqual(self.client.session["cart"][str(self.phone.pk)], 3)
        self.client.post(
            reverse("store:cart_update", args=[self.phone.pk]), {"quantity": 0}
        )
        self.assertNotIn(str(self.phone.pk), self.client.session["cart"])

        self.client.post(
            reverse("store:cart_add", args=[self.phone.pk]), {"quantity": 1}
        )
        self.client.post(reverse("store:cart_remove", args=[self.phone.pk]))
        self.assertNotIn(str(self.phone.pk), self.client.session["cart"])

    def test_cart_page_totals(self):
        self.client.post(
            reverse("store:cart_add", args=[self.phone.pk]), {"quantity": 2}
        )
        response = self.client.get(reverse("store:cart"))
        self.assertEqual(response.context["subtotal"], Decimal("5400000"))
        self.assertEqual(response.context["shipping"], Decimal("0"))
        self.assertEqual(response.context["count"], 2)


class CheckoutTests(CatalogueDataMixin, TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="buyer", password="BuyerPass123", email="buyer@example.com"
        )

    def _fill_cart(self, quantity=2):
        self.client.login(username="buyer", password="BuyerPass123")
        self.client.post(
            reverse("store:cart_add", args=[self.phone.pk]), {"quantity": quantity}
        )

    def test_checkout_requires_login(self):
        response = self.client.get(reverse("store:checkout"))
        self.assertRedirects(
            response, f"{reverse('login')}?next={reverse('store:checkout')}"
        )

    def test_checkout_creates_order_and_reduces_stock(self):
        self._fill_cart(quantity=2)
        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "Бат-Эрдэнэ Дорж",
                "email": "buyer@example.com",
                "phone": "88001234",
                "address": "Улаанбаатар, Сүхбаатар дүүрэг, 1-р хороо",
                "comment": "Оройн 18:00 цагт хүргэнэ үү.",
            },
        )
        order = Order.objects.get(user=self.user)
        self.assertRedirects(response, reverse("store:order_detail", args=[order.pk]))
        self.assertEqual(order.items.count(), 1)
        self.assertEqual(order.items.first().quantity, 2)
        self.assertEqual(order.grand_total, Decimal("5400000"))
        self.phone.refresh_from_db()
        self.assertEqual(self.phone.stock, 3)
        self.assertEqual(self.client.session["cart"], {})

    def test_checkout_validates_phone(self):
        self._fill_cart(quantity=1)
        response = self.client.post(
            reverse("store:checkout"),
            {
                "full_name": "Бат-Эрдэнэ Дорж",
                "email": "buyer@example.com",
                "phone": "123",
                "address": "Улаанбаатар",
                "comment": "",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context["form"], "phone", "Утасны дугаар хамгийн багадаа 8 оронтой байна."
        )
        self.assertFalse(Order.objects.exists())

    def test_empty_cart_redirects_to_shop(self):
        self.client.login(username="buyer", password="BuyerPass123")
        response = self.client.get(reverse("store:checkout"))
        self.assertRedirects(response, reverse("store:shop"))


class OrderAccessTests(CatalogueDataMixin, TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(username="owner", password="OwnerPass123")
        self.other = User.objects.create_user(username="other", password="OtherPass123")
        self.order = Order.objects.create(
            user=self.owner,
            full_name="Эзэмшигч",
            email="owner@example.com",
            phone="88001234",
            address="Улаанбаатар",
        )
        OrderItem.objects.create(
            order=self.order,
            product=self.phone,
            quantity=1,
            unit_price=self.phone.current_price,
        )

    def test_order_list_only_shows_own_orders(self):
        self.client.login(username="owner", password="OwnerPass123")
        response = self.client.get(reverse("store:orders"))
        self.assertContains(response, self.order.number)
        self.client.logout()
        self.client.login(username="other", password="OtherPass123")
        response = self.client.get(reverse("store:orders"))
        self.assertNotContains(response, self.order.number)

    def test_other_user_cannot_open_order_detail(self):
        self.client.login(username="other", password="OtherPass123")
        response = self.client.get(reverse("store:order_detail", args=[self.order.pk]))
        self.assertEqual(response.status_code, 404)


class AuthTests(TestCase):
    def test_register_creates_and_logs_in_user(self):
        response = self.client.post(
            reverse("store:register"),
            {
                "username": "newbuyer",
                "first_name": "Сараа",
                "last_name": "Болд",
                "email": "saraa@example.com",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertRedirects(response, reverse("store:home"))
        user = User.objects.get(username="newbuyer")
        self.assertEqual(user.email, "saraa@example.com")
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.pk)

    def test_login_page_uses_custom_form(self):
        response = self.client.get(reverse("login"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Хэрэглэгчийн нэр")
        self.assertContains(response, "Нууц үг")


class AssistantTests(CatalogueDataMixin, TestCase):
    @override_settings(AI_API_KEY="")
    def test_fallback_answer_is_saved_to_history(self):
        with mock.patch("store.views.ask_assistant", side_effect=AIError("no key")):
            response = self.client.post(
                reverse("store:assistant"), {"message": "Samsung утас санал болго"}
            )
        self.assertRedirects(response, reverse("store:assistant"))
        messages = list(ChatMessage.objects.order_by("created_at"))
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0].role, ChatMessage.ROLE_USER)
        self.assertEqual(messages[1].source, "fallback")
        self.assertIn("Демо горим", messages[1].content)
        self.assertIn(self.phone.name, messages[1].content)

    @override_settings(AI_API_KEY="")
    def test_empty_message_is_rejected(self):
        response = self.client.post(reverse("store:assistant"), {"message": "   "})
        self.assertRedirects(response, reverse("store:assistant"))
        self.assertFalse(ChatMessage.objects.exists())

    @override_settings(AI_API_KEY="")
    def test_clear_history(self):
        self.client.post(reverse("store:assistant"), {"message": "хүргэлт хэзээ"})
        self.assertTrue(ChatMessage.objects.exists())
        self.client.post(reverse("store:assistant_clear"))
        self.assertFalse(ChatMessage.objects.exists())

    def test_fallback_covers_delivery_question(self):
        answer = fallback_answer("Хүргэлт хэзээ ирэх вэ?")
        self.assertIn("Демо горим", answer)
        self.assertIn("24 цаг", answer)


class StaffCrudTests(CatalogueDataMixin, TestCase):
    def setUp(self):
        self.staff = User.objects.create_user(
            username="staff", password="StaffPass123", is_staff=True
        )
        self.customer = User.objects.create_user(
            username="customer", password="CustomerPass123"
        )
        self.valid_payload = {
            "category": self.phones.pk,
            "name": "Google Pixel 10 Pro",
            "brand": "Google",
            "description": "Цэвэр Android утас.",
            "price": "3200000",
            "stock": "6",
            "is_featured": "on",
        }

    def test_anonymous_is_redirected_to_login(self):
        response = self.client.get(reverse("store:product_create"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response.url)

    def test_non_staff_gets_403(self):
        self.client.login(username="customer", password="CustomerPass123")
        response = self.client.get(reverse("store:product_create"))
        self.assertEqual(response.status_code, 403)

    def test_staff_can_create_update_and_delete(self):
        self.client.login(username="staff", password="StaffPass123")
        response = self.client.post(reverse("store:product_create"), self.valid_payload)
        product = Product.objects.get(name="Google Pixel 10 Pro")
        self.assertRedirects(response, product.get_absolute_url())

        self.valid_payload["name"] = "Google Pixel 10 Pro XL"
        response = self.client.post(
            reverse("store:product_update", args=[product.pk]), self.valid_payload
        )
        product.refresh_from_db()
        self.assertEqual(product.name, "Google Pixel 10 Pro XL")

        response = self.client.post(reverse("store:product_delete", args=[product.pk]))
        self.assertRedirects(response, reverse("store:shop"))
        self.assertFalse(Product.objects.filter(pk=product.pk).exists())

    def test_sale_validation_is_shown_in_form(self):
        self.client.login(username="staff", password="StaffPass123")
        payload = dict(
            self.valid_payload,
            is_sale="on",
            sale_price="3500000",
        )
        response = self.client.post(reverse("store:product_create"), payload)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Хямдрын үнэ үндсэн үнээс бага байх ёстой.")
        self.assertFalse(Product.objects.filter(name="Google Pixel 10 Pro").exists())

    def test_product_used_in_order_cannot_be_deleted(self):
        order = Order.objects.create(
            full_name="Худалдан авагч",
            email="buyer@example.com",
            phone="88001234",
            address="Улаанбаатар",
        )
        OrderItem.objects.create(
            order=order, product=self.phone, quantity=1, unit_price=self.phone.price
        )
        self.client.login(username="staff", password="StaffPass123")
        response = self.client.post(reverse("store:product_delete", args=[self.phone.pk]))
        self.assertRedirects(response, self.phone.get_absolute_url())
        self.assertTrue(Product.objects.filter(pk=self.phone.pk).exists())


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ContactTests(TestCase):
    def test_valid_contact_message_is_emailed(self):
        response = self.client.post(
            reverse("store:contact"),
            {
                "name": "Бат-Эрдэнэ",
                "email": "bat@example.com",
                "subject": "Хүргэлтийн асуулт",
                "message": "Захиалгаа хэзээ хүлээж авах вэ?",
            },
        )
        self.assertRedirects(response, reverse("store:contact"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Хүргэлтийн асуулт", mail.outbox[0].subject)

    def test_short_message_is_rejected(self):
        response = self.client.post(
            reverse("store:contact"),
            {
                "name": "Бат-Эрдэнэ",
                "email": "bat@example.com",
                "subject": "Асуулт",
                "message": "Богино",
            },
        )
        self.assertEqual(response.status_code, 200)
        self.assertFormError(
            response.context["form"],
            "message",
            "Мессеж хамгийн багадаа 10 тэмдэгт байна.",
        )
        self.assertEqual(len(mail.outbox), 0)

class DiscountTests(CatalogueDataMixin, TestCase):
    def test_admin_rate_overrides_old_price(self):
        from django.forms import model_to_dict
        from .admin import ProductAdminForm

        data = model_to_dict(self.phone, exclude=["image"])
        data.update(discount_rate=20, is_sale=False)
        form = ProductAdminForm(data, instance=self.phone)
        self.assertTrue(form.is_valid(), form.errors)
        product = form.save()
        self.assertTrue(product.is_sale)
        self.assertEqual(product.current_price, Decimal("2400000"))

    def test_sort_uses_discounted_price(self):
        self.phone.sale_price = Decimal("500000")
        self.phone.save()
        for sort, first in [("price_asc", self.phone), ("price_desc", self.headphones)]:
            response = self.client.get(reverse("store:shop"), {"sort": sort, "q": "S"})
            self.assertEqual(response.context["products"][0], first)
