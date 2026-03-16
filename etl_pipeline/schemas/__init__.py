# schemas/__init__.py

# --------------------------------------
# Raw Schemas (Ingestion)
# --------------------------------------
from .raw import (
    BaseSchema,
    Customer,
    Order,
    Product,
    Seller,
    OrderReview,
    OrderPayment,
    OrderItem,
    CONFIG_MAP,
)

# --------------------------------------
# Staging Schemas (Transformed/dbt)
# --------------------------------------
from .staging import (
    BaseStagingSchema,
    StgCustomer,
    StgOrder,
    StgProduct,
    StgSeller,
    StgOrderItem,
    StgPayment,
    StgReview,
    STAGING_CONFIG_MAP,
)

# --------------------------------------
# Export List
# --------------------------------------
__all__ = [
    # Raw
    "BaseSchema",
    "Customer",
    "Order",
    "Product",
    "Seller",
    "OrderReview",
    "OrderPayment",
    "OrderItem",
    "CONFIG_MAP",
    
    # Staging
    "BaseStagingSchema",
    "StgCustomer",
    "StgOrder",
    "StgProduct",
    "StgSeller",
    "StgOrderItem",
    "StgPayment",
    "StgReview",
    "STAGING_CONFIG_MAP",
]