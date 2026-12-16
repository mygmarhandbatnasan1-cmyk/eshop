"""Build the seed fixture (7 categories + 15 products) and load it.

Run:  .venv/bin/python tools/make_fixture.py
"""

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURE = ROOT / "store" / "fixtures" / "seed.json"
FIXTURE.parent.mkdir(parents=True, exist_ok=True)

CATEGORIES = [
    ("Утас", "phones", "Ухаалаг утас, таблет", "bi-phone"),
    ("Компьютер", "computers", "Зөөврийн компьютер, монитор", "bi-laptop"),
    ("Аудио", "audio", "Чихэвч, чанга яригч", "bi-headphones"),
    ("Ухаалаг цаг", "watches", "Фитнес болон ухаалаг цаг", "bi-smartwatch"),
    ("Тоглоом", "gaming", "Консол, тоглоомын хэрэгсэл", "bi-controller"),
    ("Камер", "cameras", "Гэрэл зураг, видео камер", "bi-camera"),
    ("Дагалдах хэрэгсэл", "accessories", "Хулгана, power bank, бусад", "bi-mouse"),
]

PRODUCTS = [
    {
        "category": "phones",
        "name": "Samsung Galaxy S25 Ultra",
        "slug": "samsung-galaxy-s25-ultra",
        "brand": "Samsung",
        "price": "3500000.00",
        "sale_price": "3000000.00",
        "is_sale": True,
        "stock": 12,
        "is_featured": True,
        "description": (
            "6.9 инчийн Dynamic AMOLED 2X дэлгэц, Snapdragon 8 Elite чип, "
            "200MP камер, 12GB RAM, 256GB санах ой. S Pen болон Galaxy AI "
            "боломжуудыг дэмждэг 2025 оны флагман утас."
        ),
    },
    {
        "category": "phones",
        "name": "Apple iPhone 17 Pro 256GB",
        "slug": "apple-iphone-17-pro",
        "brand": "Apple",
        "price": "5499000.00",
        "sale_price": None,
        "is_sale": False,
        "stock": 8,
        "is_featured": True,
        "description": (
            "A19 Pro чип, 6.3 инчийн ProMotion дэлгэц, 48MP Triple Fusion "
            "камер, titanium бие, USB-C, 256GB санах ой. iOS 26-тай."
        ),
    },
    {
        "category": "computers",
        "name": 'Apple MacBook Air 13" M4',
        "slug": "apple-macbook-air-m4",
        "brand": "Apple",
        "price": "4299000.00",
        "sale_price": "3999000.00",
        "is_sale": True,
        "stock": 6,
        "is_featured": True,
        "description": (
            "M4 чип, 16GB RAM, 256GB SSD, 13.6 инчийн Liquid Retina дэлгэц, "
            "18 цаг хүртэл ажиллах батарей. 1.24 кг жинтэй, чимээгүй, "
            "зөөврийн компьютер."
        ),
    },
    {
        "category": "computers",
        "name": "Lenovo ThinkPad T14 Gen 5",
        "slug": "lenovo-thinkpad-t14",
        "brand": "Lenovo",
        "price": "3200000.00",
        "sale_price": None,
        "is_sale": False,
        "stock": 9,
        "is_featured": False,
        "description": (
            "Intel Core Ultra 7, 16GB RAM, 512GB SSD, 14 инчийн WUXGA "
            "дэлгэц, гэрэлтүүлэгтэй гар, MIL-SPEC бат бөх корпус. "
            "Бизнес хэрэглээнд тохиромжтой."
        ),
    },
    {
        "category": "audio",
        "name": "Sony WH-1000XM6",
        "slug": "sony-wh-1000xm6",
        "brand": "Sony",
        "price": "1299000.00",
        "sale_price": "1099000.00",
        "is_sale": True,
        "stock": 15,
        "is_featured": True,
        "description": (
            "Шуугиан дарагч over-ear чихэвч. 30 цагийн батарей, LDAC, "
            "Multipoint холболт, утасгүй цэнэглэлт. Хотын чимээг 95% "
            "хүртэл бууруулна."
        ),
    },
    {
        "category": "audio",
        "name": "Apple AirPods Pro 3",
        "slug": "apple-airpods-pro-3",
        "brand": "Apple",
        "price": "899000.00",
        "sale_price": None,
        "is_sale": False,
        "stock": 20,
        "is_featured": False,
        "description": (
            "Active Noise Cancellation, Adaptive Audio, олон хэлээр "
            "ярианы орчуулга. 6 цагийн батарей, цэнэглэгч хайрцагтай 30 "
            "цаг. USB-C порттой."
        ),
    },
    {
        "category": "watches",
        "name": "Apple Watch Series 11",
        "slug": "apple-watch-series-11",
        "brand": "Apple",
        "price": "1499000.00",
        "sale_price": None,
        "is_sale": False,
        "stock": 10,
        "is_featured": True,
        "description": (
            "46мм Always-On Retina дэлгэц, ECG болон цусны хүчилтөрөгчийн "
            "мэдрэгч, утасны дуудлага, 18 цагийн батарей. Усанд тэсвэртэй."
        ),
    },
    {
        "category": "watches",
        "name": "Samsung Galaxy Watch 8",
        "slug": "samsung-galaxy-watch-8",
        "brand": "Samsung",
        "price": "999000.00",
        "sale_price": "849000.00",
        "is_sale": True,
        "stock": 14,
        "is_featured": False,
        "description": (
            "44мм AMOLED дэлгэц, BioActive мэдрэгч, ухаалаг унтлагын "
            "тренер, 40 цагийн батарей, Wear OS 6. Сагсны тэмдэглэл "
            "болон бусад апп-уудыг дэмждэг."
        ),
    },
    {
        "category": "gaming",
        "name": "Sony PlayStation 5 Pro",
        "slug": "sony-playstation-5-pro",
        "brand": "Sony",
        "price": "2499000.00",
        "sale_price": None,
        "is_sale": False,
        "stock": 5,
        "is_featured": True,
        "description": (
            "4K 120fps, ray tracing, 2TB SSD, DualSense controller "
            "багтсан. PSSR технологиор дүрсний чанарыг сайжруулдаг "
            "мэргэжлийн тоглоомын консол."
        ),
    },
    {
        "category": "cameras",
        "name": "Sony Alpha 7 IV Body",
        "slug": "sony-alpha-7-iv",
        "brand": "Sony",
        "price": "4999000.00",
        "sale_price": None,
        "is_sale": False,
        "stock": 4,
        "is_featured": False,
        "description": (
            "33MP full-frame Exmor R мэдрэгч, 4K 60p видео, real-time "
            "Eye AF, 5 тэнхлэгийн IBIS. Контент бүтээгчдэд зориулсан "
            "мэргэжлийн камер."
        ),
    },
    {
        "category": "audio",
        "name": "JBL Charge 6",
        "slug": "jbl-charge-6",
        "brand": "JBL",
        "price": "599000.00",
        "sale_price": "499000.00",
        "is_sale": True,
        "stock": 18,
        "is_featured": False,
        "description": (
            "Зөөврийн Bluetooth чанга яригч, 28 цагийн батарей, IP67 "
            "ус ба тоосны хамгаалалт, powerbank функц. Гадаа, аялалд "
            "тохиромжтой."
        ),
    },
    {
        "category": "computers",
        "name": 'Apple iPad Pro 13" M4',
        "slug": "apple-ipad-pro-m4",
        "brand": "Apple",
        "price": "2999000.00",
        "sale_price": None,
        "is_sale": False,
        "stock": 7,
        "is_featured": True,
        "description": (
            "M4 чип, 13 инчийн Ultra Retina XDR дэлгэц, 256GB санах ой, "
            "Apple Pencil Pro болон Magic Keyboard дэмждэг. Зураг зүй, "
            "дизайн, ажилд зориулсан таблет."
        ),
    },
    {
        "category": "computers",
        "name": 'LG UltraGear 27" 240Hz',
        "slug": "lg-ultragear-27",
        "brand": "LG",
        "price": "1899000.00",
        "sale_price": "1699000.00",
        "is_sale": True,
        "stock": 11,
        "is_featured": True,
        "description": (
            "27 инчийн QHD IPS дэлгэц, 240Hz, 1ms хариу, HDR400, "
            "G-Sync/FreeSync Premium. Тоглоом болон дизайны ажилд "
            "тохиромжтой."
        ),
    },
    {
        "category": "accessories",
        "name": "Logitech MX Master 4",
        "slug": "logitech-mx-master-4",
        "brand": "Logitech",
        "price": "349000.00",
        "sale_price": None,
        "is_sale": False,
        "stock": 25,
        "is_featured": False,
        "description": (
            "8K DPI сенсор, MagSpeed scroll, 3 төхөөрөмжтэй зэрэг "
            "холбогдох боломж, USB-C цэнэглэлт. Урт хугацааны ажилд "
            "тохиромжтой ergonomic хулгана."
        ),
    },
    {
        "category": "accessories",
        "name": "Anker 737 Power Bank",
        "slug": "anker-737-powerbank",
        "brand": "Anker",
        "price": "249000.00",
        "sale_price": "199000.00",
        "is_sale": True,
        "stock": 30,
        "is_featured": False,
        "description": (
            "24,000mAh багтаамж, 140W PD 3.1 хурдан цэнэглэлт, 3 порт, "
            "ухаалаг дэлгэц. Зөөврийн компьютер, утас зэрэг төхөөрөмжийг "
            "цэнэглэнэ."
        ),
    },
]


def main():
    data = []
    category_ids = {}
    for pk, (name, slug, description, icon) in enumerate(CATEGORIES, start=1):
        category_ids[slug] = pk
        data.append(
            {
                "model": "store.category",
                "pk": pk,
                "fields": {
                    "name": name,
                    "slug": slug,
                    "description": description,
                    "icon": icon,
                    "image": "",
                    "sort_order": pk,
                },
            }
        )

    for pk, product in enumerate(PRODUCTS, start=1):
        fields = {key: value for key, value in product.items() if key != "category"}
        fields["category"] = category_ids[product["category"]]
        fields["image"] = f"products/{product['slug']}.jpg"
        # auto_now_add cannot fill this during loaddata, so provide explicit
        # timestamps; created_at also controls the catalogue order.
        created = datetime(2026, 12, 1, 10, 0, tzinfo=timezone(timedelta(hours=8)))
        created -= timedelta(days=pk - 1)
        fields["created_at"] = created.isoformat()
        fields["updated_at"] = created.isoformat()
        data.append({"model": "store.product", "pk": pk, "fields": fields})

    FIXTURE.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
    print(f"wrote {FIXTURE} ({len(CATEGORIES)} categories, {len(PRODUCTS)} products)")


if __name__ == "__main__":
    main()
