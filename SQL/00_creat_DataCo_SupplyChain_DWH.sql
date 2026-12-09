/*
================================================================================
SCRIPT: 00_create_database.sql
PURPOSE: Drops existing storage and creates the primary Supply Chain DWH database.
================================================================================
*/

USE master;
GO

-- Drop the DWH if it exists (allows you to rerun this script to reset everything)
IF DB_ID(N'DataCo_SupplyChain_DWH') IS NOT NULL
BEGIN
    ALTER DATABASE DataCo_SupplyChain_DWH SET SINGLE_USER WITH ROLLBACK IMMEDIATE;
    DROP DATABASE DataCo_SupplyChain_DWH;
END
GO

-- Create the new Data Warehouse
CREATE DATABASE DataCo_SupplyChain_DWH;
GO