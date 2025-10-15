# vnpay_service.py

from datetime import datetime
from urllib.parse import urlencode
import hmac
import hashlib
from flask import url_for, request

def create_vnpay_payment_url(order, transaction_code):
    VNPAY_TMNCODE = "YOUR_TMNCODE"  # Thay bằng TmnCode của bạn
    VNPAY_HASHSECRET = "YOUR_HASHSECRET" # Thay bằng HashSecret của bạn
    VNPAY_URL = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"

    vnp_Amount = int(order.total_amount) * 100
    vnp_OrderInfo = f"Thanh toan don hang {order.order_code}"
    vnp_IpAddr = request.remote_addr
    vnp_ReturnUrl = url_for('cart.vnpay_return', _external=True)
    
    input_data = {
        "vnp_Version": "2.1.0", "vnp_TmnCode": VNPAY_TMNCODE,
        "vnp_Amount": vnp_Amount, "vnp_Command": "pay",
        "vnp_CreateDate": datetime.now().strftime('%Y%m%d%H%M%S'),
        "vnp_CurrCode": "VND", "vnp_IpAddr": vnp_IpAddr,
        "vnp_Locale": 'vn', "vnp_OrderInfo": vnp_OrderInfo,
        "vnp_OrderType": "billpayment", "vnp_ReturnUrl": vnp_ReturnUrl,
        "vnp_TxnRef": transaction_code,
    }

    query_string = urlencode(sorted(input_data.items()))
    h = hmac.new(VNPAY_HASHSECRET.encode('utf-8'), query_string.encode('utf-8'), hashlib.sha512)
    secure_hash = h.hexdigest()
    payment_url = VNPAY_URL + "?" + query_string + "&vnp_SecureHash=" + secure_hash
    return payment_url