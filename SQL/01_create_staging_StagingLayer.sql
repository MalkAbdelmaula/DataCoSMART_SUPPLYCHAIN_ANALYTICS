/*
================================================================================
SCRIPT: 02_dataco_supplychain_create_staging_tables.sql
PURPOSE: Creates SQL Server staging tables for the DataCo Supply Chain DWH.
================================================================================
*/

USE DataCo_SupplyChain_DWH;
GO

-- Create Staging Schema if it doesn't exist
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'staging')
BEGIN
    EXEC('CREATE SCHEMA staging');
END
GO

-- 1. Staging Supply Chain
IF OBJECT_ID(N'staging.supply_chain', N'U') IS NULL
BEGIN
    CREATE TABLE staging.supply_chain (
        [Type]                          VARCHAR(255) NULL,
        [Days for shipping (real)]      VARCHAR(255) NULL,
        [Days for shipment (scheduled)] VARCHAR(255) NULL,
        [Benefit per order]             VARCHAR(255) NULL,
        [Sales per customer]            VARCHAR(255) NULL,
        [Delivery Status]               VARCHAR(255) NULL,
        [Late_delivery_risk]            VARCHAR(255) NULL,
        [Category Id]                   VARCHAR(255) NULL,
        [Category Name]                 VARCHAR(255) NULL,
        [Customer City]                 VARCHAR(255) NULL,
        [Customer Country]              VARCHAR(255) NULL,
        [Customer Email]                VARCHAR(255) NULL,
        [Customer Fname]                VARCHAR(255) NULL,
        [Customer Id]                   VARCHAR(255) NULL,
        [Customer Lname]                VARCHAR(255) NULL,
        [Customer Password]             VARCHAR(255) NULL,
        [Customer Segment]              VARCHAR(255) NULL,
        [Customer State]                VARCHAR(255) NULL,
        [Customer Street]               VARCHAR(255) NULL,
        [Customer Zipcode]              VARCHAR(255) NULL,
        [Department Id]                 VARCHAR(255) NULL,
        [Department Name]               VARCHAR(255) NULL,
        [Latitude]                      VARCHAR(255) NULL,
        [Longitude]                     VARCHAR(255) NULL,
        [Market]                        VARCHAR(255) NULL,
        [Order City]                    VARCHAR(255) NULL,
        [Order Country]                 VARCHAR(255) NULL,
        [Order Customer Id]             VARCHAR(255) NULL,
        [order date (DateOrders)]       VARCHAR(255) NULL,
        [Order Id]                      VARCHAR(255) NULL,
        [Order Item Cardprod Id]        VARCHAR(255) NULL,
        [Order Item Discount]           VARCHAR(255) NULL,
        [Order Item Discount Rate]      VARCHAR(255) NULL,
        [Order Item Id]                 VARCHAR(255) NULL,
        [Order Item Product Price]      VARCHAR(255) NULL,
        [Order Item Profit Ratio]       VARCHAR(255) NULL,
        [Order Item Quantity]           VARCHAR(255) NULL,
        [Sales]                         VARCHAR(255) NULL,
        [Order Item Total]              VARCHAR(255) NULL,
        [Order Profit Per Order]        VARCHAR(255) NULL,
        [Order Region]                  VARCHAR(255) NULL,
        [Order State]                   VARCHAR(255) NULL,
        [Order Status]                  VARCHAR(255) NULL,
        [Order Zipcode]                 VARCHAR(255) NULL,
        [Product Card Id]               VARCHAR(255) NULL,
        [Product Category Id]           VARCHAR(255) NULL,
        [Product Description]           NVARCHAR(MAX) NULL,
        [Product Image]                 VARCHAR(1000) NULL,
        [Product Name]                  VARCHAR(255) NULL,
        [Product Price]                 VARCHAR(255) NULL,
        [Product Status]                VARCHAR(255) NULL,
        [shipping date (DateOrders)]    VARCHAR(255) NULL,
        [Shipping Mode]                 VARCHAR(255) NULL,

        -- Metadata Columns
        batch_id                        UNIQUEIDENTIFIER NOT NULL
            CONSTRAINT df_staging_supply_chain_batch_id DEFAULT NEWID(),
        source_file                     NVARCHAR(4000) NOT NULL
            CONSTRAINT df_staging_supply_chain_source_file DEFAULT N'DataCoSupplyChainDataset.csv',
        loaded_at                       DATETIME2(6) NOT NULL
            CONSTRAINT df_staging_supply_chain_loaded_at DEFAULT SYSUTCDATETIME()
    );
END;
GO

SELECT COUNT(*) AS StagingCount FROM staging.supply_chain;
GO