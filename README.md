# EShop — Цахим дэлгүүр (Django)

F.CSM344 «Веб ба хиймэл оюун» хичээлийн **Бие даалт №2**: Django framework дээр
бүрэн ажиллагаатай болгосон онлайн дэлгүүр. Бүх бүтээгдэхүүн, ангилал, захиалга
өгөгдлийн сангаас динамикаар гарч, AI худалдан авалтын туслахтай.

![Нүүр хуудас](docs/screens/home-1440.png)

## Ажиллуулах

```bash
cd eshop
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env        # SECRET_KEY болон бусад тохиргоог засна
python manage.py migrate
python manage.py loaddata seed
python manage.py runserver
```

<http://127.0.0.1:8000/> хаягаар нээнэ.

Демо хэрэглэгчид (зөвхөн локал хөгжүүлэлтэд):

| Хэрэглэгч | Нууц үг | Эрх |
| --- | --- | --- |
| `admin` | `admin12345` | Superuser — админ болон бүтээгдэхүүний CRUD |
| `demo` | `demo12345` | Энгийн хэрэглэгч — сагс, захиалга |

Шинэ админ үүсгэх бол `python manage.py createsuperuser`.

## Хуудсууд

| URL | Тайлбар |
| --- | --- |
| `/` | Нүүр — hero, онцлох бараа, ангилал, AI блок |
| `/shop/` | Дэлгүүр — хайлт, ангилал, эрэмбэ, pagination |
| `/shop/<slug>/` | Бүтээгдэхүүний дэлгэрэнгүй + AI санал |
| `/assistant/` | AI худалдан авалтын туслах |
| `/cart/` | Сагс (session) |
| `/checkout/` | Захиалга баталгаажуулах (нэвтрэх шаардлагатай) |
| `/orders/`, `/orders/<int:pk>/` | Өөрийн захиалгын түүх |
| `/products/new/`, `/products/<int:pk>/edit/`, `/products/<int:pk>/delete/` | Ажилтны бүтээгдэхүүний CRUD |
| `/about/`, `/contact/` | Танилцуулга, холбоо барих |
| `/register/`, `/accounts/login/` | Бүртгэл, нэвтрэх |
| `/admin/` | Django admin |

## Өгөгдлийн загвар

- `Category` — ангилал; `sort_order`, icon, slug.
- `Product` — `Category`-тэй ForeignKey; үнэ, хямдрал, үлдэгдэл, зураг.
- `Order` — хэрэглэгчтэй холбоотой захиалга; хүргэлт, төлөв.
- `OrderItem` — `Order` ↔ `Product` холбоос; тоо, тухайн үеийн үнэ.
- `ChatMessage` — AI туслахын session тус бүрийн түүх, `source` (API/fallback).

Seed fixture нь **7 ангилал, 15 бүтээгдэхүүн** агуулна. Зургууд
`media/products/` дотор байгаа тул `loaddata` дараа шууд харагдана.

## AI модуль

`store/ai.py` нь OpenAI-тай нийцтэй `chat/completions` API дуудна. Түлхүүр нь
`.env`-ийн `OPENAI_API_KEY`-д хадгалагдаж, browser руу хэзээ ч гарахгүй.

- `OPENAI_API_KEY` хоосон бол **демо горим**: каталогт тулгуурласан детерминистик
  хариулт өгнө. Сайт ямар ч тохиолдолд унахгүй.
- Timeout, 401/429, сүлжээний алдаа, буруу JSON — бүгд `AIError` болж,
  fallback хариулт руу шилжинэ.
- Бүтээгдэхүүний хуудсанд scikit-learn **TF-IDF + cosine similarity**-ээр
  ижил төстэй 3 бараа санал болгоно; sklearn ажиллахгүй бол ангилал+нөөцөөр
  нөөц сонголт хийнэ.

`ChatMessage`-д хэрэглэгчийн асуулт, AI хариулт, эх сурвалж (`api`/`fallback`)
 хадгалагдана. «Түүх цэвэрлэх» товч тухайн session-ийн бичлэгүүдийг устгана.

## Тохиргоо

`.env.example`-ийг хуулж, дараах утгуудыг засна:

| Хувьсагч | Тайлбар |
| --- | --- |
| `SECRET_KEY` | Django-гийн нууц түлхүүр |
| `DEBUG` | Локалд `True`, production-д `False` |
| `ALLOWED_HOSTS` | Таслалаар тусгаарласан host-ууд |
| `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`, `AI_TIMEOUT` | AI API |
| `POSTGRES_DB` … `POSTGRES_PORT` | Хоосон үед SQLite; бөглөвөл PostgreSQL/Supabase |
| `EMAIL_BACKEND`, `CONTACT_EMAIL` | Холбоо барих формын имэйл |

`.env` файл `.gitignore`-д байгаа тул GitHub руу орохгүй.

## Тест

```bash
python manage.py test
```

36 тест: моделийн property/validation, нүүр/дэлгүүр/хайлт/шүүлт/эрэмбэ,
404, сагс нэмэх/засах/хасах/нөөцийн хязгаар, checkout болон нөөцийн хасалт,
захиалгын эрх, бүртгэл/нэвтрэлт, AI fallback ба түүх, staff CRUD ба 403,
захиалгад орсон бараа устгах хамгаалалт, холбоо барих имэйл.

## Төслийн бүтэц

```
eshop/
├── config/                 # settings, root urls, wsgi/asgi
├── store/
│   ├── models.py           # Category, Product, Order, OrderItem, ChatMessage
│   ├── views.py            # FBV + CBV, cart, checkout, AI, CRUD
│   ├── forms.py            # ModelForm + validation
│   ├── ai.py               # OpenAI API, fallback, TF-IDF
│   ├── urls.py             # named paths
│   ├── admin.py            # admin тохиргоо
│   ├── fixtures/seed.json  # 7 category + 15 product
│   ├── templates/          # base, partials, store, registration
│   └── static/store/       # CSS, JS, Bootstrap, icons, fonts
├── docs/screens/           # тайлангийн screenshot-ууд
├── media/products/         # seed бүтээгдэхүүний зургууд
├── design/                 # дизайны самбар, ERD, sitemap
├── tools/                  # fixture болон зураг үүсгэх скрипт
├── requirements.txt
└── manage.py
```

## Дизайн

Дизайны систем: бараан navbar/hero (`#121212`), цайвар цаасан фон
(`#f6f3ed`), улаан улбар өнгө (`#e8451f`), Manrope гарчиг + Inter текст.
Bootstrap 5.3.3, Bootstrap Icons, фонтууд локал файлаар ачаалагдана.
375 / 768 / 1440 px-д responsive.

Дизайны самбар, ERD, sitemap: `design/` хавтас. Дэлгэрэнгүй тайланг
`report/` хавтсаас үзнэ үү.

## Лиценз

Хичээлийн зориулалттай. Bootstrap (MIT), Bootstrap Icons (MIT),
Manrope/Inter (OFL) тус тусын лицензтэй.
