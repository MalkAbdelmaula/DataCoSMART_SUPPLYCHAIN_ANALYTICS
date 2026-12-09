/*
================================================================================
SCRIPT: 04_dataco_supplychain_silver_layer.sql
PURPOSE: Creates Cleaned, Deduplicated, and Strongly-Typed Silver table
         for DataCo Smart Supply Chain Analytics.
================================================================================
*/

USE DataCo_SupplyChain_DWH;
GO

-- ============================================================
-- Clean Up Old Objects (for safe reruns)
-- ============================================================
DROP TABLE IF EXISTS silver.supply_chain;
GO

-- Create the Silver Schema if it doesn't exist
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'silver')
BEGIN
    EXEC('CREATE SCHEMA silver');
END
GO

-- ============================================================
-- TABLE 1: silver.supply_chain
-- ============================================================
CREATE TABLE silver.supply_chain (
    -- Metadata Columns
    silver_record_id               BIGINT IDENTITY(1,1) PRIMARY KEY,
    silver_batch_id                UNIQUEIDENTIFIER NOT NULL,
    silver_loaded_at               DATETIME2 DEFAULT SYSUTCDATETIME(),

    -- Order & Transaction Identifiers
    order_id                       INT NOT NULL,
    order_item_id                  INT NOT NULL,
    order_date                     DATETIME2(0) NULL,
    order_status                   NVARCHAR(50) NULL,
    transaction_type               NVARCHAR(50) NULL,

    -- Shipping & Delivery Metrics
    shipping_date                  DATETIME2(0) NULL,
    shipping_mode                  NVARCHAR(50) NULL,
    delivery_status                NVARCHAR(50) NULL,
    days_for_shipping_real         INT NULL,
    days_for_shipment_scheduled    INT NULL,
    late_delivery_risk             BIT NULL,

    -- Customer Attributes
    customer_id                    INT NOT NULL,
    customer_fname                 NVARCHAR(100) NULL,
    customer_lname                 NVARCHAR(100) NULL,
    customer_email                 NVARCHAR(150) NULL,
    customer_segment               NVARCHAR(50) NULL,
    customer_street                NVARCHAR(255) NULL,
    customer_city                  NVARCHAR(100) NULL,
    customer_state                 NVARCHAR(100) NULL,
    customer_country               NVARCHAR(100) NULL,
    customer_zipcode               NVARCHAR(20) NULL,

    -- Product, Category & Department Attributes
    product_card_id                INT NOT NULL,
    product_name                   NVARCHAR(255) NULL,
    product_price                  DECIMAL(18,2) NULL,
    product_status                 INT NULL,
    product_description            NVARCHAR(MAX) NULL,
    product_image                  NVARCHAR(1000) NULL,
    category_id                    INT NULL,
    category_name                  NVARCHAR(100) NULL,
    department_id                  INT NULL,
    department_name                NVARCHAR(100) NULL,

    -- Order Geography
    market                         NVARCHAR(50) NULL,
    order_region                   NVARCHAR(100) NULL,
    order_country                  NVARCHAR(100) NULL,
    order_state                    NVARCHAR(100) NULL,
    order_city                     NVARCHAR(100) NULL,
    order_zipcode                  NVARCHAR(20) NULL,
    latitude                       DECIMAL(10,6) NULL,
    longitude                      DECIMAL(10,6) NULL,

    -- Financial & Order Item Measures
    order_item_quantity            INT NULL,
    order_item_product_price       DECIMAL(18,2) NULL,
    order_item_discount            DECIMAL(18,2) NULL,
    order_item_discount_rate       DECIMAL(8,4) NULL,
    sales                          DECIMAL(18,2) NULL,
    order_item_total               DECIMAL(18,2) NULL,
    sales_per_customer             DECIMAL(18,2) NULL,
    benefit_per_order              DECIMAL(18,2) NULL,
    order_profit_per_order         DECIMAL(18,2) NULL,
    order_item_profit_ratio        DECIMAL(8,4) NULL
);
GO