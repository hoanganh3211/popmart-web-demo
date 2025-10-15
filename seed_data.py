import os
import random
from app import create_app, db
from app.models.product import Product, ProductImage

# --- Tạo app context ---
app = create_app()
app.app_context().push()

# --- Xóa dữ liệu cũ ---
print("🧹 Đang xóa dữ liệu cũ...")
ProductImage.query.delete()
Product.query.delete()
db.session.commit()

# --- Danh sách sản phẩm Popmart "có hồn" hơn ---
product_names = [
    "POP MART - Molly: Retro Girl",
    "POP MART - Dimoo: Forest Adventure",
    "POP MART - Skullpanda: Cyber Love",
    "POP MART - Pucky: Dream Fairy",
    "POP MART - Labubu: Carnival Series",
    "POP MART - Hirono: Journey of Life",
    "POP MART - Bunny: Happy Everyday",
    "POP MART - Sweet Bean: Party Time",
]

# --- Đường dẫn thư mục chứa ảnh ---
IMAGE_DIR = os.path.join(app.static_folder, "img", "products")

if not os.path.exists(IMAGE_DIR):
    print(f"⚠️ Thư mục ảnh không tồn tại: {IMAGE_DIR}")
    exit()

# --- Lấy danh sách file ảnh ---
image_files = sorted(
    [f for f in os.listdir(IMAGE_DIR) if f.lower().endswith((".jpg", ".jpeg", ".png"))]
)

if not image_files:
    print("⚠️ Không tìm thấy ảnh trong static/img/products/")
    exit()

print(f"🖼️ Tìm thấy {len(image_files)} ảnh trong thư mục products/")

# --- Sinh sản phẩm và gán ảnh ---
for i, name in enumerate(product_names):
    price = random.choice([259000, 289000, 319000, 349000, 379000])
    stock = random.randint(5, 25)

    product = Product(
        name=name,
        description=f"{name} — phiên bản sưu tầm độc quyền của POP MART.",
        price=price,
        stock=stock,
    )
    db.session.add(product)
    db.session.flush()  # để lấy product.id

    # Gán ảnh — nếu ảnh còn trong danh sách
    if i < len(image_files):
        image_file = image_files[i]
    else:
        image_file = "placeholder.jpg"

    db.session.add(ProductImage(product_id=product.id, image_url=image_file))
    print(f"✅ {name} → ảnh: {image_file}")

# --- Lưu thay đổi ---
db.session.commit()
print("\n🎉 Đã thêm dữ liệu sản phẩm POP MART thành công!")
