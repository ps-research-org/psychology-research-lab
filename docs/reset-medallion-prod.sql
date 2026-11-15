-- Destructive reset for PROD: run as the workspace admin.
-- Stop running ingestion/DDL jobs before executing this script.
-- Drops only named project tables/views; keeps schemas, grants, and landing volumes.
-- Next: run apply_new_ddl, then ingest_teds_d twice.

-- Views: dependent views are dropped before their source tables.
DROP VIEW IF EXISTS workspace.gold.teds_d_substance_profile;
DROP VIEW IF EXISTS workspace.psychology_lab_prod.silver_teds_d_substance_profile;
DROP VIEW IF EXISTS workspace.silver.teds_d_labeled;
DROP VIEW IF EXISTS workspace.psychology_lab_prod.silver_teds_d_labeled;

-- Tables: dependent views are dropped before their source tables.
DROP TABLE IF EXISTS workspace.silver.teds_d;
DROP TABLE IF EXISTS workspace.psychology_lab_prod.silver_teds_d;
DROP TABLE IF EXISTS workspace.bronze.teds_d;
DROP TABLE IF EXISTS workspace.psychology_lab_prod.bronze_teds_d;
DROP TABLE IF EXISTS workspace.bronze.teds_d_label_documents;
DROP TABLE IF EXISTS workspace.psychology_lab_prod.teds_d_label_documents;
DROP TABLE IF EXISTS workspace.silver.teds_d_labels;
DROP TABLE IF EXISTS workspace.psychology_lab_prod.silver_teds_d_labels;
DROP TABLE IF EXISTS workspace.bronze.teds_d_labels;
DROP TABLE IF EXISTS workspace.psychology_lab_prod.bronze_teds_d_labels;
DROP TABLE IF EXISTS workspace.silver.quarantine_records;
DROP TABLE IF EXISTS workspace.psychology_lab_prod.quarantine_records;
DROP TABLE IF EXISTS workspace.silver.data_quality_runs;
DROP TABLE IF EXISTS workspace.psychology_lab_prod.data_quality_runs;
DROP TABLE IF EXISTS workspace.bronze.ingestion_batches;
DROP TABLE IF EXISTS workspace.psychology_lab_prod.bronze_ingestion_batches;
DROP TABLE IF EXISTS workspace.bronze.ingestion_manifest;
DROP TABLE IF EXISTS workspace.psychology_lab_prod.bronze_ingestion_manifest;

-- Reset receipts so apply_new_ddl does not skip the dropped objects.
DROP TABLE IF EXISTS workspace.bronze._ddl_deployment_history;
DROP TABLE IF EXISTS workspace.psychology_lab_prod._ddl_deployment_history;
