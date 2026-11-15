-- Destructive reset for DEV: run as the workspace admin.
-- Stop running ingestion/DDL jobs before executing this script.
-- Drops only named project tables/views; keeps schemas, grants, and landing volumes.
-- Next: run apply_new_ddl, then ingest_teds_d twice.

-- Views: dependent views are dropped before their source tables.
DROP VIEW IF EXISTS workspace.gold_dev.teds_d_substance_profile;
DROP VIEW IF EXISTS workspace.psychology_lab_dev.silver_teds_d_substance_profile;
DROP VIEW IF EXISTS workspace.silver_dev.teds_d_labeled;
DROP VIEW IF EXISTS workspace.psychology_lab_dev.silver_teds_d_labeled;

-- Tables: dependent views are dropped before their source tables.
DROP TABLE IF EXISTS workspace.silver_dev.teds_d;
DROP TABLE IF EXISTS workspace.psychology_lab_dev.silver_teds_d;
DROP TABLE IF EXISTS workspace.bronze_dev.teds_d;
DROP TABLE IF EXISTS workspace.psychology_lab_dev.bronze_teds_d;
DROP TABLE IF EXISTS workspace.bronze_dev.teds_d_label_documents;
DROP TABLE IF EXISTS workspace.psychology_lab_dev.teds_d_label_documents;
DROP TABLE IF EXISTS workspace.silver_dev.teds_d_labels;
DROP TABLE IF EXISTS workspace.psychology_lab_dev.silver_teds_d_labels;
DROP TABLE IF EXISTS workspace.bronze_dev.teds_d_labels;
DROP TABLE IF EXISTS workspace.psychology_lab_dev.bronze_teds_d_labels;
DROP TABLE IF EXISTS workspace.silver_dev.quarantine_records;
DROP TABLE IF EXISTS workspace.psychology_lab_dev.quarantine_records;
DROP TABLE IF EXISTS workspace.silver_dev.data_quality_runs;
DROP TABLE IF EXISTS workspace.psychology_lab_dev.data_quality_runs;
DROP TABLE IF EXISTS workspace.bronze_dev.ingestion_batches;
DROP TABLE IF EXISTS workspace.psychology_lab_dev.bronze_ingestion_batches;
DROP TABLE IF EXISTS workspace.bronze_dev.ingestion_manifest;
DROP TABLE IF EXISTS workspace.psychology_lab_dev.bronze_ingestion_manifest;

-- Reset receipts so apply_new_ddl does not skip the dropped objects.
DROP TABLE IF EXISTS workspace.bronze_dev._ddl_deployment_history;
DROP TABLE IF EXISTS workspace.psychology_lab_dev._ddl_deployment_history;
