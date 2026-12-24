USE BI_RevAssure;
GO
DECLARE @root NVARCHAR(400) = N'C:\portfolio\04-billing-reconciliation\data\raw\';
DECLARE @sql NVARCHAR(MAX);
TRUNCATE TABLE stg.rated_cdr; TRUNCATE TABLE stg.invoice_line;
TRUNCATE TABLE stg.service; TRUNCATE TABLE stg.tolerance_rule;
SET @sql = N'BULK INSERT stg.service FROM ''' + @root + N'services.csv'' WITH (FORMAT=''CSV'', FIRSTROW=2, FIELDTERMINATOR='','', ROWTERMINATOR=''0x0a'', TABLOCK)'; EXEC sp_executesql @sql;
SET @sql = N'BULK INSERT stg.tolerance_rule FROM ''' + @root + N'tolerance_rules.csv'' WITH (FORMAT=''CSV'', FIRSTROW=2, FIELDTERMINATOR='','', ROWTERMINATOR=''0x0a'', TABLOCK)'; EXEC sp_executesql @sql;
SET @sql = N'BULK INSERT stg.rated_cdr FROM ''' + @root + N'rated_cdr.csv'' WITH (FORMAT=''CSV'', FIRSTROW=2, FIELDTERMINATOR='','', ROWTERMINATOR=''0x0a'', TABLOCK)'; EXEC sp_executesql @sql;
SET @sql = N'BULK INSERT stg.invoice_line FROM ''' + @root + N'invoice_line.csv'' WITH (FORMAT=''CSV'', FIRSTROW=2, FIELDTERMINATOR='','', ROWTERMINATOR=''0x0a'', TABLOCK)'; EXEC sp_executesql @sql;
GO
INSERT INTO dbo.DimService (service_key, service, unit, unit_rate, tolerance_amount)
SELECT ROW_NUMBER() OVER (ORDER BY service), service, unit, unit_rate, tolerance_amount FROM stg.service;
INSERT INTO dbo.DimExceptionType (exception_key, exception_type, direction) VALUES
 (1,'Matched','Matched'),(2,'Matched - rounding','Matched'),
 (3,'Missing invoice line','Leakage'),(4,'Under-billed amount','Leakage'),
 (5,'Over-billed amount','Over-billing'),(6,'Duplicate invoice line','Over-billing'),
 (7,'Invoiced without rated CDR','Over-billing');
INSERT INTO dbo.DimDate (date_key, full_date, year, month_key, iso_week, week_start)
SELECT CAST(FORMAT(d,'yyyyMMdd') AS INT), d, YEAR(d), YEAR(d)*100+MONTH(d), DATEPART(ISO_WEEK,d),
       DATEADD(DAY, 1 - DATEPART(WEEKDAY, d), d)
FROM (SELECT DISTINCT CAST(event_ts AS DATE) AS d FROM stg.rated_cdr) x;
GO
TRUNCATE TABLE dbo.FactRatedCdr; TRUNCATE TABLE dbo.FactInvoiceLine;
INSERT INTO dbo.FactRatedCdr (cdr_id, service_key, date_key, subscriber_id, quantity, unit_rate, amount)
SELECT r.cdr_id, s.service_key, CAST(FORMAT(r.event_ts,'yyyyMMdd') AS INT), r.subscriber_id,
       r.quantity, r.unit_rate, r.amount
FROM stg.rated_cdr r JOIN dbo.DimService s ON s.service = r.service;
INSERT INTO dbo.FactInvoiceLine (invoice_id, cdr_id, service_key, invoice_date, amount)
SELECT i.invoice_id, i.cdr_id, s.service_key, i.invoice_date, i.amount
FROM stg.invoice_line i JOIN dbo.DimService s ON s.service = i.service;
GO
