from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from .models import Order, Product


class BootstrapMixin:
    """Add Bootstrap classes to all widgets used by a form."""

    def _bootstrap(self):
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            elif isinstance(widget, forms.Select):
                widget.attrs.setdefault("class", "form-select")
            elif isinstance(widget, forms.FileInput):
                widget.attrs.setdefault("class", "form-control")
            elif isinstance(widget, forms.Textarea):
                widget.attrs.setdefault("class", "form-control")
                widget.attrs.setdefault("rows", 4)
            else:
                widget.attrs.setdefault("class", "form-control")


class LoginForm(BootstrapMixin, AuthenticationForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._bootstrap()
        self.fields["username"].widget.attrs["placeholder"] = "Хэрэглэгчийн нэр"
        self.fields["password"].widget.attrs["placeholder"] = "Нууц үг"


class ProductForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Product
        fields = [
            "category",
            "name",
            "brand",
            "description",
            "price",
            "is_sale",
            "sale_price",
            "stock",
            "image",
            "is_featured",
        ]
        widgets = {
            "price": forms.NumberInput(attrs={"step": "1000", "min": "0"}),
            "sale_price": forms.NumberInput(attrs={"step": "1000", "min": "0"}),
            "description": forms.Textarea(
                attrs={"rows": 5, "placeholder": "Бүтээгдэхүүний товч тайлбар..."}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._bootstrap()
        self.fields["category"].empty_label = "Ангилал сонгох"
        self.fields["sale_price"].help_text = (
            "Зөвхөн хямдралтай үед бөглөнө. Үндсэн үнээс бага байх ёстой."
        )
        self.fields["image"].help_text = "JPG, PNG эсвэл WEBP. Хамгийн ихдээ 5 MB."

    def clean_image(self):
        image = self.cleaned_data.get("image")
        if image and hasattr(image, "size") and image.size > 5 * 1024 * 1024:
            raise forms.ValidationError("Зургийн хэмжээ 5 MB-аас бага байх ёстой.")
        return image

    def clean(self):
        cleaned = super().clean()
        is_sale = cleaned.get("is_sale")
        sale_price = cleaned.get("sale_price")
        price = cleaned.get("price")

        if is_sale and not sale_price:
            self.add_error("sale_price", "Хямдралтай бол хямдрын үнэ заавал байна.")
        if sale_price and price and sale_price >= price:
            self.add_error("sale_price", "Хямдрын үнэ үндсэн үнээс бага байх ёстой.")
        return cleaned


class CheckoutForm(BootstrapMixin, forms.ModelForm):
    class Meta:
        model = Order
        fields = ["full_name", "email", "phone", "address", "comment"]
        widgets = {
            "full_name": forms.TextInput(
                attrs={"placeholder": "Бат-Эрдэнэ Дорж"}
            ),
            "email": forms.EmailInput(attrs={"placeholder": "you@example.com"}),
            "phone": forms.TextInput(attrs={"placeholder": "8800 1234"}),
            "address": forms.TextInput(
                attrs={"placeholder": "Улаанбаатар, Сүхбаатар дүүрэг, 1-р хороо"}
            ),
            "comment": forms.Textarea(
                attrs={"rows": 3, "placeholder": "Хүргэлтийн нэмэлт мэдээлэл..."}
            ),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._bootstrap()
        self.fields["full_name"].label = "Овог нэр"
        self.fields["email"].label = "Имэйл"
        self.fields["phone"].label = "Утасны дугаар"
        self.fields["address"].label = "Хүргэлтийн хаяг"
        self.fields["comment"].label = "Тэмдэглэл"
        self.fields["comment"].required = False

    def clean_phone(self):
        phone = (self.cleaned_data.get("phone") or "").strip()
        digits = "".join(ch for ch in phone if ch.isdigit())
        if len(digits) < 8:
            raise forms.ValidationError("Утасны дугаар хамгийн багадаа 8 оронтой байна.")
        return phone


class ContactForm(BootstrapMixin, forms.Form):
    name = forms.CharField(
        label="Овог нэр", max_length=100, widget=forms.TextInput(attrs={"placeholder": "Таны нэр"})
    )
    email = forms.EmailField(
        label="Имэйл", widget=forms.EmailInput(attrs={"placeholder": "you@example.com"})
    )
    subject = forms.CharField(
        label="Сэдэв", max_length=140, widget=forms.TextInput(attrs={"placeholder": "Асуултын товч сэдэв"})
    )
    message = forms.CharField(
        label="Мессеж",
        widget=forms.Textarea(attrs={"rows": 5, "placeholder": "Асуултаа дэлгэрэнгүй бичнэ үү..."}),
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._bootstrap()

    def clean_message(self):
        message = self.cleaned_data.get("message") or ""
        if len(message.strip()) < 10:
            raise forms.ValidationError("Мессеж хамгийн багадаа 10 тэмдэгт байна.")
        return message

    def clean_name(self):
        name = (self.cleaned_data.get("name") or "").strip()
        if len(name) < 2:
            raise forms.ValidationError("Нэрээ бүрэн бичнэ үү.")
        return name


class RegisterForm(BootstrapMixin, UserCreationForm):
    first_name = forms.CharField(label="Нэр", max_length=60)
    last_name = forms.CharField(label="Овог", max_length=60)
    email = forms.EmailField(label="Имэйл")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._bootstrap()
        self.fields["username"].help_text = (
            "150 тэмдэгтээс бага. Үсэг, тоо, @/./+/-/_ ашиглаж болно."
        )
        self.fields["password1"].help_text = "Хамгийн багадаа 8 тэмдэгт."
        self.fields["password2"].help_text = "Нэгэн ижил нууц үгээ давтан бичнэ үү."

    def clean_email(self):
        email = (self.cleaned_data.get("email") or "").strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Энэ имэйл хаягаар бүртгэл үүссэн байна.")
        return email
