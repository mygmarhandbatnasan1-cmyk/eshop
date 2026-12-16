"""AI assistant and product recommendations.

The assistant talks to any OpenAI-compatible chat-completions API. The key is
read from .env and is never exposed to the browser. When the key is missing or
the API fails (timeout, quota, network), the site falls back to a deterministic
catalogue answer instead of crashing.
"""

import logging
import os
from decimal import Decimal

import requests
from django.conf import settings
from django.urls import reverse

from .models import Product

logger = logging.getLogger(__name__)


class AIError(Exception):
    """Raised when the external AI API cannot be used."""


def _price(value):
    if value is None:
        return "—"
    return f"{value:,.0f}₮"


def _product_line(product, *, include_url=True):
    line = f"{product.name} ({product.brand or product.category.name}) — {_price(product.current_price)}"
    if product.is_sale and product.discount_percent:
        line += f", {product.discount_percent}% хямдрал"
    if include_url:
        line += f" — {reverse('store:product_detail', args=[product.slug])}"
    return line


def catalog_context(limit=20):
    """Compact catalogue text handed to the language model as grounding."""
    lines = []
    for product in Product.objects.select_related("category")[:limit]:
        stock = "байгаа" if product.in_stock else "дууссан"
        lines.append(
            f"- {product.name} | {product.category.name} | {product.brand or '—'} | "
            f"{_price(product.current_price)} | {stock} | {product.description[:160]}"
        )
    return "\n".join(lines)


def ask_assistant(message, history=None):
    """Send a chat message to the configured API.

    ``history`` is a list of earlier ChatMessage objects (oldest first).
    Returns the assistant text. Raises AIError on any failure.
    """
    api_key = getattr(settings, "AI_API_KEY", "") or os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        raise AIError("OPENAI_API_KEY тохируулаагүй байна.")

    system_prompt = (
        "Та бол «Цахим дэлгүүр» (EShop) онлайн дэлгүүрийн AI худалдан авалтын туслах. "
        "Зөвхөн монгол хэлээр, товч бөгөөд найрсаг хариул. Дараах каталогийн "
        "мэдээллийг ашигла, каталогт байхгүй бүтээгдэхүүн зохиож болохгүй. "
        "Хэрэглэгчид тохирох 1–3 бүтээгдэхүүнийг нэр, үнэ, холбоосын хамт санал болго. "
        "Үнэ, үлдэгдэл, хүргэлт, баталгааны талаар каталог ба дэлгүүрийн ерөнхий "
        "нөхцөлөөс гадуур мэдээлэл зохиож болохгүй. Хариултад Markdown ашиглаж болно, "
        "гэхдээ хэт урт битгий бич. Хэрэв асуулт дэлгүүртэй холбоогүй бол эелдэгээр "
        "чиглүүл.\n\n"
        "Дэлгүүрийн мэдээлэл: Улаанбаатар хотод 24 цагийн дотор хүргэнэ. "
        "100,000₮-өөс дээш захиалгад хүргэлт үнэгүй. Бүх бүтээгдэхүүн 1 жилийн "
        "баталгаатай. Төлбөрийг хүргэлтийн үед эсвэл банкны шилжүүлгээр төлнө. "
        "Буцаалтыг 14 хоногийн дотор хийж болно.\n\n"
        f"Каталог:\n{catalog_context()}"
    )

    messages = [{"role": "system", "content": system_prompt}]
    for item in (history or [])[-6:]:
        messages.append({"role": item.role, "content": item.content[:1000]})
    messages.append({"role": "user", "content": message})

    try:
        response = requests.post(
            f"{settings.AI_BASE_URL}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": settings.AI_MODEL,
                "messages": messages,
                "temperature": 0.4,
                "max_tokens": 600,
            },
            timeout=settings.AI_TIMEOUT,
        )
        response.raise_for_status()
        payload = response.json()
        content = payload["choices"][0]["message"]["content"].strip()
        if not content:
            raise AIError("AI хоосон хариулт буцаалаа.")
        return content
    except requests.Timeout as exc:
        raise AIError("AI API хугацаа хэтэрлээ.") from exc
    except requests.RequestException as exc:
        logger.warning("AI API request failed: %s", exc)
        raise AIError("AI API-тай холбогдож чадсангүй.") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        logger.warning("Unexpected AI response: %s", exc)
        raise AIError("AI хариултын бүтэц буруу байна.") from exc


def _matching_products(message, limit=3):
    text = message.lower()
    keywords = {
        "phones": ["утас", "телефон", "iphone", "samsung", "galaxy", "pixel", "phone"],
        "computers": ["компьютер", "laptop", "macbook", "thinkpad", "ноутбук"],
        "audio": ["чихэвч", "audio", "airpods", "headphone", "speaker", "jbl", "чихэвч"],
        "watches": ["цаг", "watch", "wearable"],
        "gaming": ["тоглоом", "playstation", "ps5", "gaming", "console"],
        "cameras": ["камер", "camera", "sony alpha", "зураг"],
        "accessories": ["дагалдах", "mouse", "keyboard", "accessory", "monitor", "дэлгэц"],
    }
    matched = [
        slug for slug, words in keywords.items() if any(word in text for word in words)
    ]

    products = list(Product.objects.select_related("category").all())
    if matched:
        products = [
            p for p in products if p.category.slug in matched
        ]

    types = {
        "зөөврийн компьютер": ("зөөврийн компьютер", "ноутбук", "laptop", "macbook", "thinkpad"),
        "чихэвч": ("чихэвч", "airpods", "headphone", "earbuds", "wh-1000"),
    }
    for kind, terms in types.items():
        if kind in text:
            products = [
                p for p in products
                if any(term in f"{p.name} {p.description}".lower() for term in terms)
            ]
            break
    if "хямдарсан" in text:
        products = [p for p in products if p.is_sale]
    elif "хямд" in text or "sale" in text:
        sale = [p for p in products if p.is_sale]
        if sale:
            products = sale

    if "үнээр" in text:
        return sorted(products, key=lambda p: p.current_price)[:limit]
    products.sort(key=lambda p: (not p.is_featured, -p.stock))
    return products[:limit]


def fallback_answer(message):
    """Deterministic answer used when the API key is missing or the call fails."""
    text = message.lower().strip()
    intro = (
        "🤖 Демо горим: AI API одоогоор боломжгүй тул каталогт тулгуурлан "
        "хариулж байна.\n"
    )

    if any(word in text for word in ["сайн уу", "сайн байна", "hello", "hi"]):
        return (
            intro
            + "Сайн байна уу! Би Цахим дэлгүүрийн AI туслах. Та ямар төхөөрөмж хайж "
            "байгаагаа хэлээрэй — жишээ нь «хямд утас», «чихэвч», «тоглоомын консол» гэх мэт."
        )

    if any(word in text for word in ["хүргэлт", "хүргэх", "delivery", "хэзээ"]):
        return (
            intro
            + "Улаанбаатар хотод ажлын өдөр 24 цагийн дотор хүргэнэ. 100,000₮-өөс "
            "дээш захиалгад хүргэлт үнэгүй. Хөдөө орон нутаг руу 2–4 ажлын өдөрт "
            "хүргэнэ (шуудангийн зардал тусад нь)."
        )

    if any(word in text for word in ["баталгаа", "warranty", "эвдэр"]):
        return (
            intro
            + "Бүх бүтээгдэхүүн 12 сарын үйлдвэрийн баталгаатай. Баталгааны хугацаанд "
            "үйлдвэрийн гэмтэл гарвал үнэгүй засварлана. Хэрэглэгчийн буруугаас "
            "гарсан гэмтэл баталгаанд хамаарахгүй."
        )

    if any(word in text for word in ["төлбөр", "төлөх", "payment", "карт"]):
        return (
            intro
            + "Төлбөрийг хүргэлтийн үед бэлнээр эсвэл банкны шилжүүлгээр төлөх "
            "боломжтой. Захиалга баталгаажсаны дараа имэйлээр нэхэмжлэл илгээнэ."
        )

    if any(word in text for word in ["буцаах", "return", "солих"]):
        return (
            intro
            + "Барааг хүлээн авснаас хойш 14 хоногийн дотор анхны байдалтай, "
            "сав баглаа боодолтой бол буцаах боломжтой. Буцаалтын хүсэлтийг "
            "Холбоо барих хуудсаар илгээнэ үү."
        )

    if any(word in text for word in ["холбоо", "утасны дугаар", "ажиллах цаг", "хаяг"]):
        return (
            intro
            + "Холбоо барих: 7700-1234, hello@eshop.mn. Ажлын цаг: Даваа–Бямба, "
            "09:00–20:00. Улаанбаатар, Сүхбаатар дүүрэг, 1-р хороо, EShop төв."
        )

    matches = _matching_products(message)
    if not matches and "хямдарсан" in text:
        return intro + "Энэ ангилалд одоогоор хямдарсан бараа алга."
    if matches:
        lines = [intro + "Танд дараах бүтээгдэхүүнүүдийг санал болгож байна:"]
        for product in matches:
            lines.append(f"• {_product_line(product)}")
        lines.append("Дэлгэрэнгүй мэдээллийг бүтээгдэхүүний хуудаснаас үзнэ үү.")
        return "\n".join(lines)

    return (
        intro
        + "Таны асуултыг бүрэн ойлгосонгүй. Бүтээгдэхүүний нэр, ангилал (утас, "
        "компьютер, аудио, цаг, камер, тоглоом) эсвэл хүргэлт, баталгаа, төлбөрийн "
        "талаар тодруулан асууна уу. Манай ажилтан 7700-1234 дугаараар тусална."
    )


def similar_products(product, limit=3):
    """Content-based recommendations with TF-IDF, with a category fallback.

    Returns a list of dicts: [{"product": Product, "score": int|None}, ...]
    """
    others = list(
        Product.objects.select_related("category")
        .exclude(pk=product.pk)
        .all()
    )
    if not others:
        return []

    def document(item):
        return " ".join(
            [
                item.name,
                item.brand,
                item.category.name,
                item.category.slug,
                item.description,
            ]
        )

    ranked = []
    try:
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.metrics.pairwise import cosine_similarity

        documents = [document(product), *[document(item) for item in others]]
        matrix = TfidfVectorizer().fit_transform(documents)
        scores = cosine_similarity(matrix[0:1], matrix[1:]).flatten()
        ranked = [
            {"product": item, "score": round(float(score) * 100)}
            for item, score in sorted(
                zip(others, scores), key=lambda pair: pair[1], reverse=True
            )
            if score > 0
        ]
    except Exception as exc:  # sklearn missing or empty vocabulary
        logger.warning("Recommendation model failed: %s", exc)
        ranked = []

    selected = ranked[:limit]
    seen = {item["product"].pk for item in selected} | {product.pk}
    if len(selected) < limit:
        for item in others:
            if item.pk in seen:
                continue
            score = 0
            if item.category_id == product.category_id:
                score = 10
            selected.append({"product": item, "score": score if score else None})
            seen.add(item.pk)
            if len(selected) == limit:
                break
    return selected


def cart_total(cart):
    """Shared helper for the session cart (used by views and the context processor)."""
    total = Decimal("0.00")
    count = 0
    product_ids = [int(pk) for pk in cart.keys()]
    products = Product.objects.filter(pk__in=product_ids)
    for product in products:
        quantity = int(cart.get(str(product.pk), 0))
        count += quantity
        total += product.current_price * quantity
    return count, total
