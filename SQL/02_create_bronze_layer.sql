/*
================================================================================
SCRIPT: 03_dataco_supplychain_create_bronze_tables.sql
PURPOSE: Creates Bronze tables for DataCo Smart Supply Chain Analytics.
Note: All functional columns are VARCHAR to ensure 100% load success.
================================================================================
*/

-- Sets the context of the script to the 'DataCo_SupplyChain_DWH' database
USE DataCo_SupplyChain_DWH;
-- GO signals the end of a batch of SQL statements to be processed
GO

-- SECTION: Create the Bronze Schema
-- Checks the system metadata to see if a schema named 'bronze' already exists
IF NOT EXISTS (SELECT * FROM sys.schemas WHERE name = 'bronze')
BEGIN
    -- Executes the string as a command to create the schema (used in a block to avoid syntax rules)
    EXEC('CREATE SCHEMA bronze');
END
GO

-- SECTION 1: Supply Chain Raw Table
-- Checks if the supply_chain table already exists in the bronze schema ('U' stands for User Table)
IF OBJECT_ID(N'bronze.supply_chain', N'U') IS NULL
BEGIN
    CREATE TABLE bronze.supply_chain (
        -- METADATA COLUMNS: Used for tracking and auditing the data load
        -- A unique, auto-incrementing ID for every record in the bronze layer
        bronze_record_id               BIGINT IDENTITY(1,1) PRIMARY KEY,
        -- A unique ID for the specific run/batch that loaded this data
        load_batch_id                  UNIQUEIDENTIFIER NOT NULL DEFAULT NEWID(),
        -- Stores the name of the source file the data came from
        source_file_name               NVARCHAR(512) NOT NULL DEFAULT N'DataCoSupplyChainDataset.csv',
        -- Records the exact UTC time the row was inserted into SQL Server
        loaded_at                      DATETIME2 DEFAULT SYSUTCDATETIME(),

        -- SOURCE DATA COLUMNS: Captures the raw data from the source file
        -- VARCHAR(255) is used to prevent errors if source data has "dirty" values or unexpected formats
        [Type]                         VARCHAR(255),
        [Days for shipping (real)]     VARCHAR(255),
        [Days for shipment (scheduled)] VARCHAR(255),
        [Benefit per order]            VARCHAR(255),
        [Sales per customer]           VARCHAR(255),
        [Delivery Status]              VARCHAR(255),
        [Late_delivery_risk]           VARCHAR(255),
        [Category Id]                  VARCHAR(255),
        [Category Name]                VARCHAR(255),
        [Customer City]                VARCHAR(255),
        [Customer Country]             VARCHAR(255),
        [Customer Email]               VARCHAR(255),
        [Customer Fname]               VARCHAR(255),
        [Customer Id]                  VARCHAR(255),
        [Customer Lname]               VARCHAR(255),
        [Customer Password]            VARCHAR(255),
        [Customer Segment]             VARCHAR(255),
        [Customer State]               VARCHAR(255),
        [Customer Street]              VARCHAR(255),
        [Customer Zipcode]             VARCHAR(255),
        [Department Id]                VARCHAR(255),
        [Department Name]              VARCHAR(255),
        [Latitude]                     VARCHAR(255),
        [Longitude]                    VARCHAR(255),
        [Market]                       VARCHAR(255),
        [Order City]                   VARCHAR(255),
        [Order Country]                VARCHAR(255),
        [Order Customer Id]            VARCHAR(255),
        [order date (DateOrders)]      VARCHAR(255),
        [Order Id]                     VARCHAR(255),
        [Order Item Cardprod Id]       VARCHAR(255),
        [Order Item Discount]          VARCHAR(255),
        [Order Item Discount Rate]     VARCHAR(255),
        [Order Item Id]                VARCHAR(255),
        [Order Item Product Price]     VARCHAR(255),
        [Order Item Profit Ratio]      VARCHAR(255),
        [Order Item Quantity]          VARCHAR(255),
        [Sales]                        VARCHAR(255),
        [Order Item Total]             VARCHAR(255),
        [Order Profit Per Order]       VARCHAR(255),
        [Order Region]                 VARCHAR(255),
        [Order State]                  VARCHAR(255),
        [Order Status]                 VARCHAR(255),
        [Order Zipcode]                VARCHAR(255),
        [Product Card Id]              VARCHAR(255),
        [Product Category Id]          VARCHAR(255),
        [Product Description]          NVARCHAR(MAX),
        [Product Image]                VARCHAR(1000),
        [Product Name]                 VARCHAR(255),
        [Product Price]                VARCHAR(255),
        [Product Status]               VARCHAR(255),
        [shipping date (DateOrders)]   VARCHAR(255),
        [Shipping Mode]                VARCHAR(255)
    );
END;
GO