from flask import Blueprint, request, redirect, url_for, flash, session, render_template, jsonify
from flask_login import login_required, current_user
from ..models.product import Product
from ..models.order import Order, OrderItem, Cart, PaymentTransaction, Discount
from ..models.user import User, UserAddress
from ..routes.form import CheckoutForm, PaymentForm
from .. import db
from datetime import datetime
import uuid
from ..vnpay_service import create_vnpay_payment_url

cart = Blueprint('cart', __name__)

@cart.route('/add-to-cart/<int:product_id>', methods=['POST'])
def add_to_cart(product_id):
    product = Product.query.get_or_404(product_id)
    quantity = int(request.form.get('quantity', 1))

    if quantity <= 0:
        flash('Số lượng phải là số dương', 'error')
        return redirect(url_for('views.product_detail', product_id=product_id))
    if quantity > product.stock:
        flash('Số lượng trong kho không đủ', 'error')
        return redirect(url_for('views.product_detail', product_id=product_id))
    if 'cart' not in session:
        session['cart'] = {}
    cart_data = session['cart']
    product_id_str = str(product_id)
    if product_id_str in cart_data:
        cart_data[product_id_str]['quantity'] += quantity
    else:
        cart_data[product_id_str] = {'quantity': quantity, 'price': float(product.price)}
    session['cart'] = cart_data
    flash('Đã thêm sản phẩm vào giỏ hàng!', 'success')
    return redirect(request.referrer or url_for('views.home'))


@cart.route('/cart')
def view_cart():
    """View cart contents"""
    cart_items = []
    total = 0
    
    cart_items, total = [], 0
    if 'cart' in session:
        for pid, item in session['cart'].items():
            product = Product.query.get(int(pid))
            if product:
                subtotal = item['price'] * item['quantity']
                total += subtotal
                cart_items.append({'product': product, 'quantity': item['quantity'], 'subtotal': subtotal})
    related_products = Product.query.order_by(db.func.random()).limit(4).all()
    return render_template('cart.html', cart_items=cart_items, total=total, related_products=related_products)

@cart.route('/update-cart/<int:product_id>', methods=['POST'])
def update_cart(product_id):
    """Update quantity in cart"""
    quantity = int(request.form.get('quantity', 1))
    if 'cart' in session and str(product_id) in session['cart']:
        if quantity > 0:
            session['cart'][str(product_id)]['quantity'] = quantity
        else:
            session['cart'].pop(str(product_id), None)
        session.modified = True
    return redirect(url_for('cart.view_cart'))

@cart.route('/remove-from-cart/<int:product_id>')
def remove_from_cart(product_id):
    """Remove item from cart"""
    if 'cart' in session and str(product_id) in session['cart']:
        session['cart'].pop(str(product_id), None)
        session.modified = True
        flash('Đã xóa sản phẩm khỏi giỏ hàng.', 'success')
    return redirect(url_for('cart.view_cart'))

@cart.route('/clear-cart')
def clear_cart():
    """Clear entire cart"""
    if 'cart' in session:
        session.pop('cart')
        flash('Cart cleared', 'success')
    
    return redirect(url_for('cart.view_cart'))

@cart.route('/checkout', methods=['GET', 'POST'])
@login_required
def checkout():
    if not session.get('cart'):
        flash('Giỏ hàng của bạn đang trống.', 'warning')
        return redirect(url_for('cart.view_cart'))

    form = CheckoutForm()
    user_addresses = UserAddress.query.filter_by(user_id=current_user.id).all()
    form.address_choice.choices = [('new', 'Thêm địa chỉ giao hàng mới')] + \
                                  [(str(addr.id), f"{addr.recipient_name} - {addr.address}") for addr in user_addresses]

    # --- Tính toán tổng tiền (Logic này được giữ nguyên từ code của bạn) ---
    cart_items, subtotal = [], 0
    for pid, item in session['cart'].items():
        product = Product.query.get(int(pid))
        if product:
            item_total = item['price'] * item['quantity']
            subtotal += item_total
            cart_items.append({'product': product, 'quantity': item['quantity'], 'subtotal': item_total})

    discount_amount, discount = 0, None
    # (Giả sử bạn đã có logic apply discount, phần này giữ nguyên)
    
    total = subtotal - discount_amount
    shipping_fee = 30000 if total < 500000 else 0
    final_total = total + shipping_fee

    if form.validate_on_submit():
         
        try:
            # 1. Xử lý địa chỉ nhận hàng
            if form.address_choice.data == 'new':
                # Tạo địa chỉ mới nếu người dùng chọn
                if not all([form.recipient_name.data, form.phone_number.data, form.address.data]):
                    flash('Vui lòng điền đầy đủ thông tin cho địa chỉ mới.', 'error')
                    return redirect(url_for('cart.checkout'))
                address = UserAddress(
                    user_id=current_user.id,
                    recipient_name=form.recipient_name.data,
                    phone_number=form.phone_number.data,
                    address=form.address.data,
                    city=form.city.data,
                    # 👇 Thêm dòng này để cung cấp giá trị cho postal_code
                    postal_code=form.postal_code.data or '', 
                    country=form.country.data
                )
                db.session.add(address)
                db.session.flush() # Lấy ID của địa chỉ vừa tạo
            else:
                # Sử dụng địa chỉ đã có
                address = UserAddress.query.get(int(form.address_choice.data))
                if not address or address.user_id != current_user.id:
                    flash('Địa chỉ không hợp lệ.', 'error')
                    return redirect(url_for('cart.checkout'))

            # 2. Tạo đơn hàng (Order)
            payment_method = form.payment_method.data # Lấy từ form
            order = Order(
                user_id=current_user.id,
                address_id=address.id,
                total_amount=final_total,
                payment_method=payment_method,
                order_code=f"POPMART-{str(uuid.uuid4())[:8].upper()}",
                status='processing' if payment_method == 'cod' else 'pending_payment',
                payment_status='unpaid'
            )
            db.session.add(order)
            db.session.flush() # Lấy ID của đơn hàng

            # 3. Tạo các mục trong đơn hàng (OrderItem) và cập nhật kho
            for item in cart_items:
                order_item = OrderItem(
                    order_id=order.id, product_id=item['product'].id,
                    quantity=item['quantity'], price=item['product'].price
                )
                db.session.add(order_item)
                item['product'].stock -= item['quantity'] # Trừ số lượng tồn kho

            # 4. Phân luồng xử lý theo phương thức thanh toán
            if payment_method == 'cod':
                db.session.commit()
                session.pop('cart', None)
                flash('Bạn đã đặt hàng thành công!', 'success')
                return redirect(url_for('cart.order_confirmation', order_id=order.id))

            elif payment_method == 'vnpay':
                # Tạo một giao dịch thanh toán để theo dõi
                transaction = PaymentTransaction(
                    order_id=order.id, user_id=current_user.id, amount=final_total,
                    payment_method='vnpay', status='pending',
                    transaction_code=f"TXN-{order.order_code}"
                )
                db.session.add(transaction)
                db.session.commit()
                
                # Tạo URL VNPAY và chuyển hướng người dùng
                payment_url = create_vnpay_payment_url(order, transaction.transaction_code)
                session.pop('cart', None)
                return redirect(payment_url)

        except Exception as e:
            db.session.rollback()
            flash('Đã xảy ra lỗi khi đặt hàng. Vui lòng thử lại.', 'danger')
            print(f"!!! CHECKOUT ERROR: {e}") # Lỗi sẽ in ra terminal
    
    # In lỗi validation ra terminal nếu form không hợp lệ
    elif request.method == 'POST':
        print("!!! FORM VALIDATION FAILED:", form.errors)

    return render_template('checkout.html', form=form, cart_items=cart_items,
                           user_addresses=user_addresses, subtotal=subtotal,
                           discount_amount=discount_amount, shipping_fee=shipping_fee,
                           final_total=final_total)


@cart.route('/order-confirmation/<int:order_id>')
@login_required
def order_confirmation(order_id):
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    return render_template('order_confirmation.html', order=order)

@cart.route('/vnpay_return')
@login_required
def vnpay_return():
    data = request.args.to_dict()
    if not data.get('vnp_TxnRef'):
        flash('Phản hồi từ VNPAY không hợp lệ.', 'danger')
        return redirect(url_for('cart.checkout'))

    # TODO: Bắt buộc phải xác thực chữ ký vnp_SecureHash ở đây trong môi trường production

    transaction = PaymentTransaction.query.filter_by(transaction_code=data.get('vnp_TxnRef')).first()
    if not transaction:
        flash('Giao dịch không tồn tại.', 'danger')
        return redirect(url_for('views.home'))
    
    order = transaction.order
    response_code = data.get('vnp_ResponseCode')

    if response_code == '00': # Giao dịch thành công
        order.status = 'processing'
        order.payment_status = 'paid'
        transaction.status = 'success'
        transaction.vnpay_transaction_no = data.get('vnp_TransactionNo')
        flash('Thanh toán đơn hàng thành công!', 'success')
    else: # Giao dịch thất bại
        order.status = 'payment_failed'
        transaction.status = 'failed'
        flash('Thanh toán thất bại. Vui lòng thử lại hoặc chọn phương thức khác.', 'danger')
    
    db.session.commit()
    return redirect(url_for('cart.order_confirmation', order_id=order.id))



@cart.route('/my-orders')
@login_required
def my_orders():
    """User's order history"""
    orders = Order.query.filter_by(user_id=current_user.id).order_by(Order.placed_at.desc()).all()
    return render_template('my_orders.html', orders=orders)

@cart.route('/addresses')
@login_required
def manage_addresses():
    """Manage user's shipping addresses"""
    addresses = UserAddress.query.filter_by(user_id=current_user.id).order_by(UserAddress.is_default.desc()).all()
    return render_template('addresses.html', addresses=addresses)

@cart.route('/add-address', methods=['GET', 'POST'])
@login_required
def add_address():
    """Add new shipping address"""
    if request.method == 'POST':
        recipient_name = request.form.get('recipient_name')
        phone_number = request.form.get('phone_number')
        address = request.form.get('address')
        city = request.form.get('city')
        postal_code = request.form.get('postal_code')
        country = request.form.get('country')
        is_default = request.form.get('is_default') == 'on'
        
        if is_default:
            # Remove default from other addresses
            UserAddress.query.filter_by(user_id=current_user.id, is_default=True).update({'is_default': False})
        
        new_address = UserAddress(
            user_id=current_user.id,
            recipient_name=recipient_name,
            phone_number=phone_number,
            address=address,
            city=city,
            postal_code=postal_code,
            country=country,
            is_default=is_default
        )
        
        db.session.add(new_address)
        db.session.commit()
        
        flash('Địa chỉ đã được thêm thành công!', 'success')
        return redirect(url_for('cart.manage_addresses'))
    
    return render_template('add_address.html')

@cart.route('/edit-address/<int:address_id>', methods=['GET', 'POST'])
@login_required
def edit_address(address_id):
    """Edit existing shipping address"""
    address = UserAddress.query.filter_by(id=address_id, user_id=current_user.id).first_or_404()
    
    if request.method == 'POST':
        address.recipient_name = request.form.get('recipient_name')
        address.phone_number = request.form.get('phone_number')
        address.address = request.form.get('address')
        address.city = request.form.get('city')
        address.postal_code = request.form.get('postal_code')
        address.country = request.form.get('country')
        is_default = request.form.get('is_default') == 'on'
        
        if is_default and not address.is_default:
            # Remove default from other addresses
            UserAddress.query.filter_by(user_id=current_user.id, is_default=True).update({'is_default': False})
        
        address.is_default = is_default
        db.session.commit()
        
        flash('Địa chỉ đã được cập nhật thành công!', 'success')
        return redirect(url_for('cart.manage_addresses'))
    
    return render_template('edit_address.html', address=address)

@cart.route('/delete-address/<int:address_id>', methods=['POST'])
@login_required
def delete_address(address_id):
    """Delete shipping address"""
    address = UserAddress.query.filter_by(id=address_id, user_id=current_user.id).first_or_404()
    
    if address.is_default:
        flash('Không thể xóa địa chỉ mặc định!', 'error')
        return redirect(url_for('cart.manage_addresses'))
    
    db.session.delete(address)
    db.session.commit()
    
    flash('Địa chỉ đã được xóa thành công!', 'success')
    return redirect(url_for('cart.manage_addresses'))

@cart.route('/set-default-address/<int:address_id>', methods=['POST'])
@login_required
def set_default_address(address_id):
    """Set address as default"""
    address = UserAddress.query.filter_by(id=address_id, user_id=current_user.id).first_or_404()
    
    if not address.is_default:
        # Remove default from other addresses
        UserAddress.query.filter_by(user_id=current_user.id, is_default=True).update({'is_default': False})
        
        # Set this address as default
        address.is_default = True
        db.session.commit()
        
        flash('Đã đặt làm địa chỉ mặc định!', 'success')

    return redirect(url_for('cart.manage_addresses'))

@cart.route('/order-detail/<int:order_id>')
@login_required
def order_detail(order_id):
    """View detailed information of a specific order"""
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()
    return render_template('order_detail.html', order=order)

@cart.route('/cancel-order/<int:order_id>', methods=['POST'])
@login_required
def cancel_order(order_id):
    """Cancel an order (only if pending and unpaid)"""
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()

    if order.status != 'pending' or order.payment_status != 'unpaid':
        flash('Không thể hủy đơn hàng này!', 'error')
        return redirect(url_for('cart.my_orders'))

    try:
        # Restore product stock
        for item in order.items:
            item.product.stock += item.quantity

        # Update order status
        order.status = 'canceled'

        # Update payment transaction status
        for transaction in order.payment_transactions:
            transaction.status = 'canceled'

        db.session.commit()
        flash('Đơn hàng đã được hủy thành công!', 'success')

    except Exception as e:
        db.session.rollback()
        flash('Có lỗi xảy ra khi hủy đơn hàng!', 'error')
        print(f"Error canceling order: {e}")

    return redirect(url_for('cart.my_orders'))

@cart.route('/reorder/<int:order_id>')
@login_required
def reorder(order_id):
    """Add items from a previous order to cart"""
    order = Order.query.filter_by(id=order_id, user_id=current_user.id).first_or_404()

    if 'cart' not in session:
        session['cart'] = {}

    cart = session['cart']
    items_added = 0

    for item in order.items:
        # Check if product is still available
        if item.product.is_active and item.product.stock > 0:
            product_id_str = str(item.product.id)
            quantity_to_add = min(item.quantity, item.product.stock)

            if product_id_str in cart:
                # Check if we can add more
                current_quantity = cart[product_id_str]['quantity']
                max_addable = item.product.stock - current_quantity
                if max_addable > 0:
                    cart[product_id_str]['quantity'] += min(quantity_to_add, max_addable)
                    items_added += 1
            else:
                cart[product_id_str] = {
                    'quantity': quantity_to_add,
                    'price': float(item.product.price)
                }
                items_added += 1

    session['cart'] = cart
    session.modified = True

    if items_added > 0:
        flash(f'Đã thêm {items_added} sản phẩm vào giỏ hàng!', 'success')
    else:
        flash('Không có sản phẩm nào có thể thêm vào giỏ hàng!', 'warning')

    return redirect(url_for('cart.view_cart'))

@cart.route('/apply-discount', methods=['POST'])
@login_required
def apply_discount():
    """Apply discount code during checkout"""
    discount_code = request.form.get('discount_code', '').strip()

    if not discount_code:
        flash('Vui lòng nhập mã giảm giá!', 'error')
        return redirect(url_for('cart.checkout'))

    # Calculate current cart total
    cart_total = 0
    if 'cart' in session and session['cart']:
        for product_id, item in session['cart'].items():
            cart_total += item['price'] * item['quantity']

    discount = Discount.query.filter_by(code=discount_code).first()
    
    if not discount:
        flash('Mã giảm giá không tồn tại!', 'error')
    elif not discount.is_valid(cart_total):
        flash('Mã giảm giá không hợp lệ hoặc đã hết hạn!', 'error')
    else:
        # Store discount code in session for checkout
        session['discount_code'] = discount_code
        discount_amount = discount.calculate_discount(cart_total)
        flash(f'Áp dụng mã giảm giá thành công! Giảm {"{:,.0f}".format(discount_amount)} VND', 'success')

    return redirect(url_for('cart.checkout'))

@cart.route('/remove-discount', methods=['POST'])
@login_required
def remove_discount():
    """Remove applied discount code"""
    if 'discount_code' in session:
        session.pop('discount_code')
        flash('Đã xóa mã giảm giá!', 'info')

    return redirect(url_for('cart.checkout'))
