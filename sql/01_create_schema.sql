/* Billing reconciliation - SQL Server 2022 model. Run order: 01, 02, 03. */
IF DB_ID('BI_RevAssure') IS NULL CREATE DATABASE BI_RevAssure;
GO
USE BI_RevAssure;
GO
IF SCHEMA_ID('stg') IS NULL EXEC('CREATE SCHEMA stg');
GO
DROP TABLE IF EXISTS stg.rated_cdr, stg.invoice_line, stg.service, stg.tolerance_rule;
GO
CREATE TABLE stg.service (
    service           NVARCHAR(10)  NOT NULL,
    unit              NVARCHAR(20)  NOT NULL,
    unit_rate         DECIMAL(8,2)  NOT NULL,
    tolerance_amount  DECIMAL(6,2)  NOT NULL
);
CREATE TABLE stg.tolerance_rule (
    rule_id   INT           NOT NULL,
    rule      NVARCHAR(80)  NOT NULL,
    tolerance NVARCHAR(40)  NOT NULL,
    treatment NVARCHAR(80)  NOT NULL
);
CREATE TABLE stg.rated_cdr (
    cdr_id        NVARCHAR(12)  NOT NULL,
    subscriber_id NVARCHAR(10)  NOT NULL,
    event_ts      DATETIME2(0)  NOT NULL,
    service       NVARCHAR(10)  NOT NULL,
    quantity      DECIMAL(12,2) NOT NULL,
    unit          NVARCHAR(20)  NOT NULL,
    unit_rate     DECIMAL(8,2)  NOT NULL,
    amount        DECIMAL(12,2) NOT NULL
);
CREATE TABLE stg.invoice_line (
    invoice_id    NVARCHAR(12)  NOT NULL,
    cdr_id        NVARCHAR(12)  NOT NULL,
    subscriber_id NVARCHAR(10)  NOT NULL,
    service       NVARCHAR(10)  NOT NULL,
    invoice_date  DATE          NOT NULL,
    amount        DECIMAL(12,2) NOT NULL
);
GO
DROP TABLE IF EXISTS dbo.FactRatedCdr, dbo.FactInvoiceLine, dbo.DimService, dbo.DimDate, dbo.DimExceptionType;
GO
CREATE TABLE dbo.DimDate (
    date_key INT NOT NULL PRIMARY KEY, full_date DATE NOT NULL, year SMALLINT NOT NULL,
    month_key INT NOT NULL, iso_week TINYINT NOT NULL, week_start DATE NOT NULL
);
CREATE TABLE dbo.DimService (
    service_key      TINYINT      NOT NULL PRIMARY KEY,
    service          NVARCHAR(10) NOT NULL,
    unit             NVARCHAR(20) NOT NULL,
    unit_rate        DECIMAL(8,2) NOT NULL,
    tolerance_amount DECIMAL(6,2) NOT NULL
);
CREATE TABLE dbo.DimExceptionType (
    exception_key  TINYINT      NOT NULL PRIMARY KEY,
    exception_type NVARCHAR(40) NOT NULL,
    direction      NVARCHAR(14) NOT NULL     -- Leakage / Over-billing / Matched
);
CREATE TABLE dbo.FactRatedCdr (
    cdr_id       NVARCHAR(12)  NOT NULL PRIMARY KEY,
    service_key  TINYINT       NOT NULL REFERENCES dbo.DimService(service_key),
    date_key     INT           NOT NULL REFERENCES dbo.DimDate(date_key),
    subscriber_id NVARCHAR(10) NOT NULL,
    quantity     DECIMAL(12,2) NOT NULL,
    unit_rate    DECIMAL(8,2)  NOT NULL,
    amount       DECIMAL(12,2) NOT NULL
);
CREATE TABLE dbo.FactInvoiceLine (
    invoice_id   NVARCHAR(12)  NOT NULL PRIMARY KEY,
    cdr_id       NVARCHAR(12)  NOT NULL,
    service_key  TINYINT       NOT NULL REFERENCES dbo.DimService(service_key),
    invoice_date DATE          NOT NULL,
    amount       DECIMAL(12,2) NOT NULL
);
GO
