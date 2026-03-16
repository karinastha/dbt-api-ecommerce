"""
Pydantic schemas for comprehensive data validation.
Validates data BEFORE loading to PostgreSQL.
"""
from typing import Any, Optional
from pydantic import BaseModel, Field, validator, root_validator


class RawRecordBase(BaseModel):
    """Base schema with data quality validations."""
    
    class Config:
        extra = 'allow'
        arbitrary_types_allowed = True
    
    @root_validator(pre=True)
    def check_not_empty(cls, values):
        """Ensure record is not empty."""
        if not values or all(v is None or v == '' for v in values.values()):
            raise ValueError("Record cannot be empty")
        return values


class RawProduct(RawRecordBase):
    """Product validation with quality checks."""
    product_id: str = Field(..., min_length=1, description="Product ID is required")
    
    @validator('product_id')
    def validate_product_id(cls, v):
        if not v or str(v).strip() == '':
            raise ValueError("product_id cannot be empty or whitespace")
        return str(v).strip()


class RawCustomer(RawRecordBase):
    """Customer validation with quality checks."""
    customer_id: str = Field(..., min_length=1, description="Customer ID is required")
    
    @validator('customer_id')
    def validate_customer_id(cls, v):
        if not v or str(v).strip() == '':
            raise ValueError("customer_id cannot be empty")
        return str(v).strip()


class RawSeller(RawRecordBase):
    """Seller validation."""
    seller_id: str = Field(..., min_length=1, description="Seller ID is required")
    
    @validator('seller_id')
    def validate_seller_id(cls, v):
        if not v or str(v).strip() == '':
            raise ValueError("seller_id cannot be empty")
        return str(v).strip()


class RawOrder(RawRecordBase):
    """Order validation."""
    order_id: str = Field(..., min_length=1, description="Order ID is required")
    
    @validator('order_id')
    def validate_order_id(cls, v):
        if not v or str(v).strip() == '':
            raise ValueError("order_id cannot be empty")
        return str(v).strip()


class RawOrderReview(RawRecordBase):
    """Review validation."""
    review_id: str = Field(..., min_length=1, description="Review ID is required")
    order_id: str = Field(..., min_length=1, description="Order ID is required")
    
    @validator('review_id', 'order_id')
    def validate_ids(cls, v):
        if not v or str(v).strip() == '':
            raise ValueError("ID cannot be empty")
        return str(v).strip()


class RawOrderPayment(RawRecordBase):
    """Payment validation."""
    order_id: str = Field(..., min_length=1, description="Order ID is required")
    payment_sequential: Any = None
    
    @validator('order_id')
    def validate_order_id(cls, v):
        if not v or str(v).strip() == '':
            raise ValueError("order_id cannot be empty")
        return str(v).strip()


class RawOrderItem(RawRecordBase):
    """Order item validation."""
    order_id: str = Field(..., min_length=1, description="Order ID is required")
    order_item_id: Any = None
    
    @validator('order_id')
    def validate_order_id(cls, v):
        if not v or str(v).strip() == '':
            raise ValueError("order_id cannot be empty")
        return str(v).strip()


# Schema mapping for endpoint validation
SCHEMA_MAP = {
    "products": RawProduct,
    "customers": RawCustomer,
    "sellers": RawSeller,
    "orders": RawOrder,
    "orders_reviews": RawOrderReview,
    "orders_payments": RawOrderPayment,
    "orders_items": RawOrderItem,
}
