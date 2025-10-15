import os, re, random
from datetime import date
from PIL import Image
from app import create_app, db
from app.models.product import Product, ProductImage

# ====== CONFIG ======
IMG_DIR = os.path.join("app", "static", "img", "products")
WIPE_OLD_PRODUCTS = True
PRICE_CHOICES = [259000, 279000, 299000, 319000, 339000, 359000, 379000, 399000, 429000]
BRAND_KEYWORDS = [
    'molly','pucky','skullpanda','dimoo','labubu','crybaby',
    'hirono','satyr','duckoo','bunny','sweet_bean','mega','hitchhiker'
]
SUFFIXES = [
    "Dreams", "Moments", "Journey", "Collection", "Fantasy",
    "Wonderland", "Adventure", "Memories", "Secrets", "Stories"
]
EXCLUDE_KEYWORDS = [
    "banner", "bloom", "promo", "ad", "view", "logo",
    "popmart", "click", "cover", "series", "bg"
]
MAX_BANNER_RATIO = 3.0  # nếu ảnh có tỉ lệ ngang/dọc quá lớn thì coi là banner
# =====================

def normalize_filename(fn):
    name = os.path.splitext(fn)[0].lower()
    name = re.sub(r'\d{3,}', '', name)
    name = re.sub(r'[^a-z]+', '_', name)
    name = re.sub(r'_+', '_', name).strip('_')
    return name

def should_exclude(fn):
    name = fn.lower()
    if any(k in name for k in EXCLUDE_KEYWORDS):
        return True
    # loại ảnh banner theo tỉ lệ
    path = os.path.join(IMG_DIR, fn)
    try:
        with Image.open(path) as img:
            w, h = img.size
            ratio = max(w/h, h/w)
            if ratio > MAX_BANNER_RATIO:
                return True
    except Exception:
        return True
    return False

def pick_brand_from_key(key):
    for kw in BRAND_KEYWORDS:
        if kw in key:
            return kw.title()
    return None

def make_name(key):
    brand = pick_brand_from_key(key)
    suffix = random.choice(SUFFIXES)
    if brand:
        return f"{brand} {suffix}"
    else:
        base = random.choice(["Dreamy", "Lucky", "Fairy", "Galaxy", "Sweet", "Mini", "Cozy"])
        return f"{base} {suffix}"

def main():
    app = create_app()
    app.app_context().push()

    if WIPE_OLD_PRODUCTS:
        print("🧹 Clearing old product data...")
        ProductImage.query.delete()
        Product.query.delete()
        db.session.commit()

    files = [
        f for f in os.listdir(IMG_DIR)
        if f.lower().endswith((".jpg", ".png", ".jpeg")) and not should_exclude(f)
    ]
    if not files:
        raise SystemExit("⚠️ Không có ảnh sản phẩm hợp lệ!")

    used_prices = set()
    for i, fn in enumerate(files, 1):
        key = normalize_filename(fn)
        name = make_name(key)
        price = random.choice([p for p in PRICE_CHOICES if p not in used_prices] or PRICE_CHOICES)
        used_prices.add(price)
        stock = random.randint(5, 25)
        release_date = date(2023, random.randint(1, 12), random.randint(1, 28))

        product = Product(
            name=name,
            description=f"{name} — phiên bản sưu tầm độc quyền, thiết kế tinh xảo và cá tính riêng.",
            price=price,
            stock=stock,
            date_released=release_date,
            is_active=True
        )
        db.session.add(product)
        db.session.flush()
        db.session.add(ProductImage(product_id=product.id, image_url=f"img/products/{fn}"))

        print(f"✅ {i:02d}. {name} ({price:,} VND)")

    db.session.commit()
    print("\n🎉 Done! Banner đã bị loại sạch khỏi danh sách sản phẩm.")

if __name__ == "__main__":
    main()
