from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field

# Base Config: Forbid extra columns to ensure dbt didn't select * accidentally
class BaseStagingSchema(BaseModel):
    model_config = ConfigDict(extra='forbid', from_attributes=True)

# 1. Staging Customers
class StgCustomer(BaseStagingSchema):
    customer_id: str
    customer_unique_id: str
    zip_code: str
    customer_city: str
    customer_state: str

# 2. Staging Orders
class StgOrder(BaseStagingSchema):
    order_id: str
    customer_id: str
    order_status: str
    # These must be valid Python datetimes now, not strings
    purchase_at: Optional[datetime]
    approved_at: Optional[datetime]
    delivered_at: Optional[datetime]
    estimated_delivery_at: Optional[datetime]

# 3. Staging Products
class StgProduct(BaseStagingSchema):
    product_id: str
    category_name_pt: Optional[str]
    category_name_en: Optional[str]
    # Must be actual numbers
    photos_qty: Optional[int]
    weight_g: Optional[float]
    length_cm: Optional[float]
    height_cm: Optional[float]
    width_cm: Optional[float]

# 4. Staging Sellers
class StgSeller(BaseStagingSchema):
    seller_id: str
    zip_code: str
    seller_city: str
    state: str

# 5. Staging Order Items
class StgOrderItem(BaseStagingSchema):
    order_id: str
    order_item_id: str # Keep as str or int based on your SQL? Your SQL selects it directly.
    product_id: str
    seller_id: str
    shipping_limit_date: Optional[datetime]
    price: float
    freight_value: float

# 6. Staging Payments
class StgPayment(BaseStagingSchema):
    order_id: str
    payment_sequential: Optional[int]
    payment_type: Optional[str]
    payment_installments: Optional[int]
    payment_value: Optional[float]

# 7. Staging Reviews
class StgReview(BaseStagingSchema):
    review_id: str
    order_id: str
    review_score: Optional[int]
    review_comment_title: Optional[str]
    review_message: Optional[str]
    review_creation_date: Optional[datetime]
    review_answer_timestamp: Optional[datetime]

# CONFIG MAP for the Validator
STAGING_CONFIG_MAP = {
    'stg_customers': {
        'schema': StgCustomer, 
        'pk': 'customer_id'
    },
    'stg_orders': {
        'schema': StgOrder, 
        'pk': 'order_id'
    },
    'stg_products': {
        'schema': StgProduct, 
        'pk': 'product_id'
    },
    'stg_sellers': {
        'schema': StgSeller, 
        'pk': 'seller_id'
    },
    'stg_order_items': {
        'schema': StgOrderItem, 
        'pk': ['order_id', 'order_item_id']  # Composite Key
    },
    'stg_order_payments': {
        'schema': StgPayment, 
        'pk': ['order_id', 'payment_sequential'] # Composite Key
    },
    'stg_order_reviews': {
        'schema': StgReview, 
        'pk': 'review_id'
    }
}