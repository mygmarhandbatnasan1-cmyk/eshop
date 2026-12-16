from decimal import ROUND_HALF_UP

from django import forms
from django.contrib import admin
from django.utils.html import format_html

from .models import Category, ChatMessage, Order, OrderItem, Product

admin.site.site_header = "Цахим дэлгүүр — удирдлага"
admin.site.site_title = "Цахим дэлгүүр"
admin.site.index_title = "Дэлгүүрийн өгөгдөл"


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "product_count", "sort_order", "icon")
    list_editable = ("sort_order",)
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ("name",)

    @admin.display(description="Бүтээгдэхүүн")
    def product_count(self, obj):
        return obj.products.count()


class ProductAdminForm(forms.ModelForm):
    discount_rate = forms.IntegerField(
        label="Хямдрал (%)", min_value=1, max_value=99, required=False,
        help_text="Хувь оруулбал хадгалах үед хямдралыг идэвхжүүлж, үнийг шинээр бодно. Гараар үнэ оруулах бол хоосон үлдээнэ.",
    )

    class Meta:
        model = Product
        fields = "__all__"

    def clean(self):
        data = super().clean()
        rate = data.get("discount_rate")
        price = data.get("price")
        if rate and price is not None:
            amount = (price * (100 - rate) / 100).to_integral_value(rounding=ROUND_HALF_UP)
            if amount <= 0 or amount >= price:
                self.add_error("discount_rate", "Бүхэл төгрөгөөр хямдрал тооцох боломжгүй байна.")
            else:
                data.update(is_sale=True, sale_price=amount)
        return data


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    form = ProductAdminForm
    list_display = (
        "thumbnail",
        "name",
        "category",
        "price",
        "sale_price",
        "is_sale",
        "stock",
        "is_featured",
    )
    list_editable = ("is_sale", "is_featured", "stock")
    list_filter = ("category", "is_sale", "is_featured", "brand")
    search_fields = ("name", "brand", "description")
    prepopulated_fields = {"slug": ("name",)}
    list_select_related = ("category",)
    fieldsets = (
        ("Үндсэн мэдээлэл", {"fields": ("category", "name", "slug", "brand")}),
        ("Тайлбар", {"fields": ("description", "image")}),
        ("Үнэ ба үлдэгдэл", {"fields": ("price", "is_sale", "discount_rate", "sale_price", "stock")}),
        ("Онцлох", {"fields": ("is_featured",)}),
    )

    @admin.display(description="Зураг")
    def thumbnail(self, obj):
        if obj.image:
            return format_html(
                '<img src="{}" alt="" style="height:44px;width:52px;'
                'object-fit:cover;border-radius:6px">',
                obj.image.url,
            )
        return "—"


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ("unit_price", "subtotal")

    @admin.display(description="Дүн")
    def subtotal(self, obj):
        return obj.subtotal


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "number",
        "full_name",
        "email",
        "status",
        "item_count_display",
        "total_display",
        "created_at",
    )
    list_filter = ("status", "created_at")
    search_fields = ("full_name", "email", "phone", "id")
    inlines = [OrderItemInline]
    readonly_fields = ("user", "created_at", "updated_at")
    date_hierarchy = "created_at"

    @admin.display(description="Мөр")
    def item_count_display(self, obj):
        return obj.item_count

    @admin.display(description="Нийт")
    def total_display(self, obj):
        return f"{obj.grand_total:,.0f}₮"


@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = ("order", "product", "quantity", "unit_price", "subtotal")
    list_filter = ("order__status",)
    search_fields = ("product__name", "order__full_name")


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ("short_content", "role", "source", "user", "session_key", "created_at")
    list_filter = ("role", "source", "created_at")
    search_fields = ("content", "session_key")
    readonly_fields = ("session_key", "user", "role", "content", "source", "created_at")

    @admin.display(description="Агуулга")
    def short_content(self, obj):
        return obj.content[:70]
