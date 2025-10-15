from flask_wtf import FlaskForm
from wtforms import StringField, RadioField, TextAreaField, FloatField, IntegerField, SelectMultipleField, FileField, DateField, BooleanField, SubmitField, SelectField
from wtforms.validators import DataRequired, Length, NumberRange
from flask_wtf.file import FileAllowed, MultipleFileField
from wtforms.validators import DataRequired, Length, Optional 

class ShopItemForm(FlaskForm):
    name = StringField('Name', validators=[DataRequired(), Length(min=2, max=200)])
    description = TextAreaField('Description')
    price = FloatField('Price', validators=[DataRequired(), NumberRange(min=0)])
    stock = IntegerField('Stock', validators=[DataRequired(), NumberRange(min=0)])
    collection = StringField('Collection', validators=[Length(max=100)])  # Optional field with max length
    image = MultipleFileField('Image', validators=[
        FileAllowed(['jpg', 'jpeg', 'png', 'gif'], 'Images only!')
    ])  # Changed to MultipleFileField to support multiple files
    date_released = DateField('Release Date')
    is_active = BooleanField('Active', default=True)
    is_featured = BooleanField('Featured', default=False)
    submit = SubmitField('Submit')

class UpdateOrderForm(FlaskForm):
    status = SelectField('Trạng thái đơn hàng', choices=[
        ('processing', 'Đang xử lý'),
        ('shipped', 'Đã gửi hàng'),
        ('delivered', 'Đã giao thành công'),
        ('canceled', 'Đã hủy')
    ], validators=[DataRequired()])
    tracking_number = StringField('Mã vận đơn (nếu có)')
    submit = SubmitField('Cập nhật')
    
class AddToCartForm(FlaskForm):
    quantity = IntegerField('Quantity', validators=[
        DataRequired(), 
        NumberRange(min=1, message='Quantity must be at least 1')
    ], default=1, render_kw={
        'min': 1,
        'class': 'quantity-input'
    })

class CheckoutForm(FlaskForm):
    # --- Trường chọn địa chỉ ---
    address_choice = SelectField('Chọn địa chỉ', validators=[DataRequired()])

    # --- Các trường cho địa chỉ mới ---
    recipient_name = StringField('Tên người nhận', validators=[Optional(), Length(min=2, max=100)])
    phone_number = StringField('Số điện thoại', validators=[Optional(), Length(min=9, max=15)])
    address = TextAreaField('Địa chỉ chi tiết', validators=[Optional(), Length(min=5, max=200)])
    city = StringField('Thành phố/Tỉnh')
    country = StringField('Quốc gia')
    postal_code = StringField('Mã bưu điện (tùy chọn)') # Thêm trường này nếu bạn có

    # --- Trường chọn phương thức thanh toán (Rất quan trọng) ---
    payment_method = RadioField(
        'Phương thức thanh toán',
        choices=[
            ('cod', 'Thanh toán khi nhận hàng (COD)'),
            ('vnpay', 'Thanh toán qua VNPAY')
        ],
        default='cod',
        validators=[DataRequired()]
    )
    
    # --- Các trường khác ---
    discount_code = StringField('Mã giảm giá')
    accept_terms = BooleanField('Tôi đồng ý với các điều khoản', validators=[DataRequired()])
    
    # --- Nút đặt hàng ---
    submit = SubmitField('Hoàn tất đặt hàng')
    

class PaymentForm(FlaskForm):
    payment_method = SelectField('Phương thức thanh toán', 
                               choices=[('cod', 'Thanh toán khi nhận hàng (COD)'), 
                                       ('bank', 'Chuyển khoản ngân hàng'),
                                       ('momo', 'Ví MoMo'),
                                       ('zalopay', 'ZaloPay')],
                               validators=[DataRequired()])
    
    # Bank transfer fields (shown when bank is selected)
    bank_name = StringField('Tên ngân hàng', validators=[Length(max=100)])
    account_number = StringField('Số tài khoản', validators=[Length(max=20)])
    account_name = StringField('Tên chủ tài khoản', validators=[Length(max=100)])
    
    # E-wallet fields
    wallet_number = StringField('Số ví điện tử', validators=[Length(max=20)])
    
    submit = SubmitField('Xác nhận thanh toán')
