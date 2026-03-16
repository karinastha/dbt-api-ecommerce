from typing import Optional
from pydantic import BaseModel, ConfigDict

# Base configuration
class BaseSchema(BaseModel):
    # We use 'extra="forbid"' to strictly enforce the contract.
    # If the API sends a new column we didn't expect, we want it to fail validation
    # and go to the invalid table so we are alerted to the schema change.
    model_config = ConfigDict(extra='forbid') 

# 1. Customers
class Customer(BaseSchema):
    customer_id: str
    customer_unique_id: str
    customer_zip_code_prefix: str  
    customer_city: str
    customer_state: str

# 2. Orders
class Order(BaseSchema):
    order_id: str
    customer_id: str
    order_status: str
    order_purchase_timestamp: str
    order_approved_at: Optional[str] = None
    order_delivered_carrier_date: Optional[str] = None
    order_delivered_customer_date: Optional[str] = None
    order_estimated_delivery_date: Optional[str] = None

# 3. Products
class Product(BaseSchema):
    product_id: str
    product_category_name: Optional[str] = None
    product_category_name_english: Optional[str] = None
    product_name_length: Optional[str] = None
    product_description_length: Optional[str] = None
    product_photos_qty: Optional[str] = None
    product_weight_g: Optional[str] = None
    product_length_cm: Optional[str] = None
    product_height_cm: Optional[str] = None
    product_width_cm: Optional[str] = None

# 4. Sellers
class Seller(BaseSchema):
    seller_id: str
    seller_zip_code_prefix: str
    seller_city: str
    seller_state: str

# 5. Order Reviews
class OrderReview(BaseSchema):
    review_id: str
    order_id: str
    review_score: str  
    review_comment_title: Optional[str] = None
    review_comment_message: Optional[str] = None
    review_creation_date: Optional[str] = None
    review_answer_timestamp: Optional[str] = None

# 6. Order Payments
class OrderPayment(BaseSchema):
    order_id: str
    payment_sequential: str
    payment_type: str
    payment_installments: str
    payment_value: str

# 7. Order Items
class OrderItem(BaseSchema):
    order_id: str
    order_item_id: str
    product_id: str
    seller_id: str
    shipping_limit_date: str
    price: str
    freight_value: str

# --- THIS WAS MISSING ---
# Configuration Map: Links Filename -> Table Name -> Schema
CONFIG_MAP = {
    'customers.json': {
        'table': 'customers',
        'schema': Customer
    },
    'orders.json': {
        'table': 'orders',
        'schema': Order
    },
    'products.json': {
        'table': 'products',
        'schema': Product
    },
    'sellers.json': {
        'table': 'sellers',
        'schema': Seller
    },
    'orders_items.json': {
        'table': 'order_items',
        'schema': OrderItem
    },
    'orders_payments.json': {
        'table': 'order_payments',
        'schema': OrderPayment
    },
    'orders_reviews.json': {
        'table': 'order_reviews',
        'schema': OrderReview
    }
}