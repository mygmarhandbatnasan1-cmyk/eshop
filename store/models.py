from decimal import Decimal

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils.text import slugify


class Category(models.Model):
    """Product category (Утас, Компьютер, Аудио ...)."""

    name = models.CharField("нэр", max_length=80, unique=True)
    slug = models.SlugField("slug", max_length=90, unique=True, blank=True)
    description = models.TextField("тайлбар", blank=True)
    icon = models.CharField(
        "Bootstrap icon",
        max_length=50,
        blank=True,
        help_text="Жишээ: bi-phone, bi-laptop",
    )
    image = models.ImageField("зураг", upload_to="categories/", blank=True)
    sort_order = models.PositiveSmallIntegerField("эрэмбэ", default=0)

    class Meta:
        ordering = ["sort_order", "name"]
        verbose_name = "Ангилал"
        verbose_name_plural = "Ангилалууд"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name, allow_unicode=True) or "category"
            slug, index = base, 2
            while Category.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f"{base}-{index}"
                index += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("store:shop") + f"?category={self.slug}"


class Product(models.Model):
    """A product that belongs to exactly one category."""

    category = models.ForeignKey(
        Category,
        verbose_name="ангилал",
        on_delete=models.PROTECT,
        related_name="products",
    )
    name = models.CharField("нэр", max_length=140)
    slug = models.SlugField("slug", max_length=160, unique=True, blank=True)
    brand = models.CharField("брэнд", max_length=60, blank=True)
    description = models.TextField("тайлбар")
    price = models.DecimalField("үнэ", max_digits=12, decimal_places=2)
    sale_price = models.DecimalField(
        "хямдрын үнэ",
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    is_sale = models.BooleanField("хямдралтай", default=False)
    stock = models.PositiveIntegerField("үлдэгдэл", default=0)
    image = models.ImageField("зураг", upload_to="products/", blank=True)
    is_featured = models.BooleanField("онцлох", default=False)
    created_at = models.DateTimeField("үүссэн", auto_now_add=True)
    updated_at = models.DateTimeField("шинэчлэгдсэн", auto_now=True)

    class Meta:
        ordering = ["-created_at", "name"]
        verbose_name = "Бүтээгдэхүүн"
        verbose_name_plural = "Бүтээгдэхүүнүүд"
        indexes = [
            models.Index(fields=["slug"]),
            models.Index(fields=["is_sale", "-created_at"]),
        ]

    def __str__(self):
        return self.name

    def clean(self):
        super().clean()
        if self.is_sale:
            if self.sale_price is None:
                raise ValidationError(
                    {"sale_price": "Хямдралтай бол хямдрын үнэ заавал байна."}
                )
            if self.price is not None and self.sale_price >= self.price:
                raise ValidationError(
                    {"sale_price": "Хямдрын үнэ үндсэн үнээс бага байх ёстой."}
                )
        elif self.sale_price is not None and self.price is not None:
            if self.sale_price >= self.price:
                raise ValidationError(
                    {"sale_price": "Хямдрын үнэ үндсэн үнээс бага байх ёстой."}
                )

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name, allow_unicode=True) or "product"
            slug, index = base, 2
            while Product.objects.exclude(pk=self.pk).filter(slug=slug).exists():
                slug = f"{base}-{index}"
                index += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("store:product_detail", args=[self.slug])

    @property
    def current_price(self):
        if self.is_sale and self.sale_price is not None:
            return self.sale_price
        return self.price

    @property
    def discount_percent(self):
        if self.is_sale and self.sale_price and self.price:
            return round((self.price - self.sale_price) / self.price * 100)
        return 0

    @property
    def saving(self):
        if self.is_sale and self.sale_price and self.price:
            return self.price - self.sale_price
        return Decimal("0.00")

    @property
    def in_stock(self):
        return self.stock > 0


class Order(models.Model):
    """A checkout record. Products are attached through OrderItem."""

    STATUS_NEW = "new"
    STATUS_PAID = "paid"
    STATUS_SHIPPED = "shipped"
    STATUS_DELIVERED = "delivered"
    STATUS_CANCELLED = "cancelled"
    STATUS_CHOICES = [
        (STATUS_NEW, "Шинэ"),
        (STATUS_PAID, "Төлөгдсөн"),
        (STATUS_SHIPPED, "Хүргэлтэнд гарсан"),
        (STATUS_DELIVERED, "Хүргэгдсэн"),
        (STATUS_CANCELLED, "Цуцлагдсан"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="хэрэглэгч",
        on_delete=models.SET_NULL,
        related_name="orders",
        null=True,
        blank=True,
    )
    full_name = models.CharField("овог нэр", max_length=120)
    email = models.EmailField("имэйл")
    phone = models.CharField("утас", max_length=30)
    address = models.CharField("хаяг", max_length=240)
    comment = models.TextField("нэмэлт тэмдэглэл", blank=True)
    shipping = models.DecimalField(
        "хүргэлтийн төлбөр", max_digits=12, decimal_places=2, default=0
    )
    status = models.CharField(
        "төлөв", max_length=20, choices=STATUS_CHOICES, default=STATUS_NEW
    )
    created_at = models.DateTimeField("үүссэн", auto_now_add=True)
    updated_at = models.DateTimeField("шинэчлэгдсэн", auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Захиалга"
        verbose_name_plural = "Захиалгууд"

    def __str__(self):
        return f"#{self.pk} — {self.full_name}" if self.pk else self.full_name

    @property
    def number(self):
        return f"ES-{self.pk:05d}" if self.pk else "ES-НОВ"

    @property
    def total(self):
        return sum((item.subtotal for item in self.items.all()), Decimal("0.00"))

    @property
    def grand_total(self):
        return self.total + (self.shipping or Decimal("0.00"))

    @property
    def item_count(self):
        return sum(item.quantity for item in self.items.all())


class OrderItem(models.Model):
    order = models.ForeignKey(
        Order, verbose_name="захиалга", on_delete=models.CASCADE, related_name="items"
    )
    product = models.ForeignKey(
        Product,
        verbose_name="бүтээгдэхүүн",
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    quantity = models.PositiveIntegerField("тоо", default=1)
    unit_price = models.DecimalField("нэгжийн үнэ", max_digits=12, decimal_places=2)

    class Meta:
        verbose_name = "Захиалгын мөр"
        verbose_name_plural = "Захиалгын мөрүүд"
        constraints = [
            models.UniqueConstraint(
                fields=["order", "product"], name="unique_product_per_order"
            )
        ]

    def __str__(self):
        return f"{self.quantity} × {self.product.name}"

    @property
    def subtotal(self):
        return self.unit_price * self.quantity


class ChatMessage(models.Model):
    """AI assistant history. Stored per browser session (and user if logged in)."""

    ROLE_USER = "user"
    ROLE_ASSISTANT = "assistant"
    ROLE_CHOICES = [(ROLE_USER, "Хэрэглэгч"), (ROLE_ASSISTANT, "AI туслах")]
    SOURCE_CHOICES = [
        ("api", "AI API"),
        ("fallback", "Каталогын демо"),
    ]

    session_key = models.CharField("session", max_length=40, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="chat_messages",
    )
    role = models.CharField(max_length=12, choices=ROLE_CHOICES)
    content = models.TextField()
    source = models.CharField(
        max_length=12, choices=SOURCE_CHOICES, blank=True, default=""
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "pk"]
        verbose_name = "Чат мессеж"
        verbose_name_plural = "Чат мессежүүд"

    def __str__(self):
        return f"{self.role}: {self.content[:40]}"
