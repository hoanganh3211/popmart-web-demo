# seed_images_to_products.py
import os, re, random
from app import create_app, db
from app.models.product import Product, ProductImage
from datetime import date

# --- CONFIG ---
IMG_DIR = os.path.join("app", "static", "img", "products")
# nếu muốn xóa images cũ trong DB trước khi seed: True
WIPE_OLD_IMAGES = False
# nếu muốn xóa products cũ trước khi tạo: False (an toàn)
WIPE_OLD_PRODUCTS = False
# ----------------

app = create_app()
app.app_context().push()

if not os.path.isdir(IMG_DIR):
    raise SystemExit(f"Image folder not found: {IMG_DIR}")

files = [f for f in os.listdir(IMG_DIR) if os.path.isfile(os.path.join(IMG_DIR, f)) and not f.startswith('.')]
if not files:
    raise SystemExit(f"No image files found in {IMG_DIR}")

print(f"Found {len(files)} image files.")

if WIPE_OLD_IMAGES:
    print("Wiping old ProductImage rows...")
    ProductImage.query.delete()
    db.session.commit()

if WIPE_OLD_PRODUCTS:
    print("Wiping old Product rows...")
    Product.query.delete()
    db.session.commit()

# Grouping strategy:
# 1) Try to find a timestamp-like group: _YYYYMMDD_HHMMSS_
# 2) If not found, group by the first 10 chars of filename (non-alphanum normalized)
pattern = re.compile(r"_(\d{8}_\d{6})_")

groups = {}
for fname in files:
    m = pattern.search(fname)
    if m:
        key = m.group(1)
    else:
        stem = os.path.splitext(fname)[0].lower()
        # normalize non-alnum to underscore, take prefix
        key = re.sub(r'[^a-z0-9]+', '_', stem)[:12]
    groups.setdefault(key, []).append(fname)

print(f"Grouped into {len(groups)} groups (will create up to this many products).")

# For each group create a product and attach images
created = 0
for i, (key, imgs) in enumerate(groups.items(), start=1):
    # create product with Popmart-ish name
    product_name = f"Popmart Figure {i}"
    # avoid duplicate names - ensure unique
    existing = Product.query.filter_by(name=product_name).first()
    if existing:
        product = existing
        print(f"Using existing product id={product.id} name='{product.name}'")
    else:
        price = random.choice([249000, 269000, 299000, 329000, 359000, 399000, 429000, 459000])
        stock = random.randint(3, 30)
        release = date(2023, random.randint(1,12), random.randint(1,28))
        product = Product(
            name=product_name,
            description=f"Auto-generated sample product for group {key}",
            price=price,
            stock=stock,
            date_released=release,
            is_active=True
        )
        db.session.add(product)
        db.session.flush()  # get id
        created += 1
        print(f"Created product id={product.id} name='{product.name}' ({len(imgs)} images)")

    # Add images for this product
    for fn in imgs:
        # store path as 'img/products/<filename>' so templates handle both cases
        url = f"img/products/{fn}"
        # avoid duplicate image rows
        exists_img = ProductImage.query.filter_by(product_id=product.id, image_url=url).first()
        if exists_img:
            print(f"  skip (exists) image {fn}")
            continue
        img_row = ProductImage(product_id=product.id, image_url=url)
        db.session.add(img_row)
        print(f"  added image {fn}")

# commit all
db.session.commit()
print(f"\nDone. Created {created} new products and linked images to DB.")
print("You can now run the app and check /products and product detail pages.")
