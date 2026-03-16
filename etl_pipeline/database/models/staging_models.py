"""
Pydantic models for staging layer validation.
These models validate and transform data from raw JSONB to typed staging tables.
"""
from pydantic import BaseModel, Field, field_validator
from typing import Optional
from datetime import datetime
from decimal import Decimal


class ProductStaging(BaseModel):
    """Pydantic model for product validation."""
    product_id: str = Field(..., min_length=1, max_length=255)
    product_category_name: Optional[str] = None
    product_category_name_english: Optional[str] = None
    product_name_length: Optional[int] = Field(None, ge=0)
    product_description_length: Optional[int] = Field(None, ge=0)
    product_photos_qty: Optional[int] = Field(None, ge=0)
    product_weight_g: Optional[Decimal] = Field(None, ge=0)
    product_length_cm: Optional[Decimal] = Field(None, ge=0)
    product_height_cm: Optional[Decimal] = Field(None, ge=0)
    product_width_cm: Optional[Decimal] = Field(None, ge=0)
    
    @field_validator('product_category_name', 'product_category_name_english')
    @classmethod
    def strip_whitespace(cls, v):
        """Strip extra whitespace from category names."""
        if v:
            return v.strip()
        return v
    
    class Config:
        str_strip_whitespace = True


class CustomerStaging(BaseModel):
    """Pydantic model for customer validation."""
    customer_id: str = Field(..., min_length=1, max_length=255)
    customer_unique_id: Optional[str] = Field(None, max_length=255)
    customer_zip_code_prefix: Optional[str] = Field(None, max_length=50)
    customer_city: Optional[str] = Field(None, max_length=255)
    customer_state: Optional[str] = Field(None, max_length=2)
    
    @field_validator('customer_state')
    @classmethod
    def validate_state(cls, v):
        """Validate and normalize Brazilian state codes (2 letters)."""
        if v:
            v = v.strip().upper()
            if len(v) != 2:
                raise ValueError(f"Invalid state code: {v}. Must be 2 letters.")
        return v
    
    class Config:
        str_strip_whitespace = True


class SellerStaging(BaseModel):
    """Pydantic model for seller validation."""
    seller_id: str = Field(..., min_length=1, max_length=255)
    seller_zip_code_prefix: Optional[str] = Field(None, max_length=50)
    seller_city: Optional[str] = Field(None, max_length=255)
    seller_state: Optional[str] = Field(None, max_length=2)
    
    @field_validator('seller_state')
    @classmethod
    def validate_state(cls, v):
        """Validate and normalize Brazilian state codes (2 letters)."""
        if v:
            v = v.strip().upper()
            if len(v) != 2:
                raise ValueError(f"Invalid state code: {v}. Must be 2 letters.")
        return v
    
    class Config:
        str_strip_whitespace = True


class OrderStaging(BaseModel):
    """Pydantic model for order validation."""
    order_id: str = Field(..., min_length=1, max_length=255)
    customer_id: str = Field(..., min_length=1, max_length=255)
    order_status: Optional[str] = Field(None, max_length=50)
    order_purchase_timestamp: Optional[datetime] = None
    order_approved_at: Optional[datetime] = None
    order_delivered_carrier_date: Optional[datetime] = None
    order_delivered_customer_date: Optional[datetime] = None
    order_estimated_delivery_date: Optional[datetime] = None
    
    @field_validator('order_status')
    @classmethod
    def normalize_status(cls, v):
        """Normalize order status."""
        if v:
            return v.strip().lower()
        return v
    
    class Config:
        str_strip_whitespace = True


class OrderReviewStaging(BaseModel):
    """Pydantic model for order review validation."""
    review_id: str = Field(..., min_length=1, max_length=255)
    order_id: str = Field(..., min_length=1, max_length=255)
    review_score: Optional[int] = Field(None, ge=1, le=5)
    review_comment_title: Optional[str] = None
    review_comment_message: Optional[str] = None
    review_creation_date: Optional[datetime] = None
    review_answer_timestamp: Optional[datetime] = None
    
    @field_validator('review_score')
    @classmethod
    def validate_score(cls, v):
        """Ensure review score is between 1 and 5."""
        if v is not None and (v < 1 or v > 5):
            raise ValueError(f"Review score must be between 1 and 5, got {v}")
        return v
    
    class Config:
        str_strip_whitespace = True


class OrderPaymentStaging(BaseModel):
    """Pydantic model for order payment validation."""
    order_id: str = Field(..., min_length=1, max_length=255)
    payment_sequential: Optional[int] = None
    payment_type: Optional[str] = Field(None, max_length=100)
    payment_installments: Optional[int] = Field(None, gt=0)
    payment_value: Optional[Decimal] = Field(None, ge=0)
    
    @field_validator('payment_type')
    @classmethod
    def normalize_payment_type(cls, v):
        """Normalize payment type."""
        if v:
            return v.strip().lower()
        return v
    
    class Config:
        str_strip_whitespace = True


class OrderItemStaging(BaseModel):
    """Pydantic model for order item validation."""
    order_id: str = Field(..., min_length=1, max_length=255)
    order_item_id: int = Field(..., ge=1)
    product_id: str = Field(..., min_length=1, max_length=255)
    seller_id: str = Field(..., min_length=1, max_length=255)
    shipping_limit_date: Optional[datetime] = None
    price: Optional[Decimal] = Field(None, ge=0)
    freight_value: Optional[Decimal] = Field(None, ge=0)
    
    class Config:
        str_strip_whitespace = True
