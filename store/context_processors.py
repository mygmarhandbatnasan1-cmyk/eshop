from .ai import cart_total
from .models import Category


def store_extras(request):
    """Cart badge and footer navigation shared by every template."""
    cart = request.session.get("cart", {})
    cart_count = 0
    if isinstance(cart, dict) and cart:
        cart_count, _total = cart_total(cart)
    return {
        "cart_count": cart_count,
        "nav_categories": Category.objects.all()[:8],
    }
