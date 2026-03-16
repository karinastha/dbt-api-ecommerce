{% docs __overview__ %}

# E-Commerce Data Warehouse Documentation

## 🎯 Project Overview

This dbt project transforms raw e-commerce operational data into a dimensional model optimized for analytics.

**Built with:** dbt Core + PostgreSQL  
**Architecture:** ELT (Extract → Load → Transform)  
**Last Updated:** February 2026

---

## 📊 Data Architecture

### Three-Layer Architecture

```
┌─────────────────┐
│   RAW LAYER     │  ← Python ETL extracts from API
│   (JSONB)       │     • Preserves source structure
└────────┬────────┘     • Hourly/daily refreshes
         │
         ▼
┌─────────────────┐
│ STAGING LAYER   │  ← Type casting & validation
│   (Views)       │     • JSONB → typed columns
└────────┬────────┘     • Data quality filtering
         │
         ▼
┌─────────────────┐
│  MARTS LAYER    │  ← Dimensional model
│  (Tables)       │     • Star schema
└─────────────────┘     • 7 dims + 4 facts
```

---

## 🗂️ Dimensional Model

### Dimension Tables (7)

| Table | Grain | Purpose |
|-------|-------|---------|
| **dim_customer** | One row per customer | Customer segmentation, geography |
| **dim_product** | One row per SKU | Product performance, category trends |
| **dim_seller** | One row per vendor | Seller performance, fulfillment analysis |
| **dim_date** | One row per day (2016-2020) | Time-series analysis, trending |
| **dim_order_status** | One row per status type | Order funnel analysis |
| **dim_payment_method** | One row per payment type | Payment preference analysis |
| **dim_review_detail** | One row per review | Sentiment analysis, review text |

### Fact Tables (4)

| Table | Grain | Key Metrics |
|-------|-------|-------------|
| **fact_orders** | One row per order | Revenue, freight, cycle times |
| **fact_order_items** | One row per line item | Product mix, seller attribution |
| **fct_payments** | One row per payment | Installments, payment methods |
| **fct_reviews** | One row per review | Ratings, response times |

---

## 🔄 Data Freshness

| Source Table | Refresh Frequency | SLA |
|--------------|-------------------|-----|
| **orders** | Hourly | 12 hour warn / 24 hour error |
| **order_items** | Hourly | 12 hour warn |
| **order_payments** | Hourly | 12 hour warn |
| **products** | Daily (2 AM UTC) | 24 hour warn / 48 hour error |
| **customers** | Daily (3 AM UTC) | 24 hour warn / 48 hour error |
| **sellers** | Daily (3 AM UTC) | 24 hour warn |
| **order_reviews** | Daily (4 AM UTC) | 24 hour warn |

---

## ✅ Data Quality Framework

### Test Coverage
- **50+ automated tests** across staging + marts layers
- **Generic tests:** `unique`, `not_null`, `relationships`, `accepted_values`
- **Custom tests:** Payment reconciliation, date logic validation

### Validation Strategy

**Staging Layer:**
- Type validation (numeric, date formats)
- Required field presence
- Deduplication

**Marts Layer:**
- Referential integrity (FK relationships)
- Business rule enforcement
- Surrogate key uniqueness

**Quarantine Pattern:**
- Invalid products → `invalid_products` table
- Preserves audit trail without polluting analytics

---

## 🚀 Key Features

### 1. **Surrogate Keys (MD5 Hashing)**
- Future-proof for slowly changing dimensions
- Prevents natural key collisions
- Pattern: `MD5(CAST(natural_key AS VARCHAR))`

### 2. **Unknown Member Rows**
- `dim_date.date_key = -1` for missing dates
- Enables complete outer joins without NULL keys

### 3. **Data Quality Macros**
Custom validation utilities in `macros/data_quality.sql`:
- `validate_not_null()` - JSONB null handling
- `validate_type_numeric()` - Regex type checking
- `incremental_filter()` - Optimized incremental loads
- `safe_cast_numeric()` - Error-resistant casting

### 4. **Business Metrics**
Pre-calculated KPIs in fact tables:
- **Order cycle times:** `time_to_approve_hours`, `days_to_ship`
- **Delivery performance:** `actual_vs_estimated_difference`
- **Review timing:** `days_to_review`

---

## 📈 Common Use Cases

### Business Analyst Queries

**Top Products by Revenue:**
```sql
SELECT 
    p.product_category,
    SUM(oi.price) as revenue
FROM fact_order_items oi
JOIN dim_product p ON oi.product_key = p.product_key
GROUP BY 1
ORDER BY 2 DESC;
```

**Customer Lifetime Value:**
```sql
SELECT 
    c.customer_state,
    COUNT(DISTINCT o.order_id) as orders,
    SUM(o.total_order_price) as ltv
FROM fact_orders o
JOIN dim_customer c ON o.customer_key = c.customer_key
GROUP BY 1;
```

**Seller Performance:**
```sql
SELECT 
    s.seller_city,
    AVG(o.days_to_ship) as avg_days_to_ship
FROM fact_order_items oi
JOIN dim_seller s ON oi.seller_key = s.seller_key
JOIN fact_orders o ON oi.order_key = o.order_key
GROUP BY 1;
```

---

## 🛠️ Development Workflow

```bash
# 1. Install dependencies
cd ecom_transformation
dbt deps

# 2. Run staging layer only
dbt run --select staging.*

# 3. Run marts layer only
dbt run --select marts.*

# 4. Run tests
dbt test

# 5. Check source freshness
dbt source freshness

# 6. Generate docs
dbt docs generate
dbt docs serve
```

---

## 📚 Data Lineage

Visual data lineage graph shows:
- **Raw → Staging → Marts** transformation flow
- Foreign key relationships between facts/dimensions
- Upstream dependencies for each model

**Access:** Run `dbt docs serve` and click the graph icon (bottom right)

---

## 👥 Support & Contribution

**Data Team Contact:** analytics@company.com  
**Documentation Updates:** Submit PR to update model `schema.yml` files  
**Bug Reports:** Create issue in project repository

---

## 🔐 Data Governance

**PII Handling:**
- Customer CPF (tax ID) is pre-hashed in source API
- No plain-text PII stored in warehouse

**Access Control:**
- Raw schema: ETL service account only
- Staging schema: Data engineering team
- Marts schema: All analysts (read-only)

**Retention:**
- Raw: 90 days rolling
- Staging: Not persisted (views only)
- Marts: 5 year retention

{% enddocs %}
