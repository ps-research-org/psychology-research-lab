-- Run once in the Databricks SQL editor as your admin user.
-- This provisions environment schemas and minimum DDL creation privileges.
CREATE SCHEMA IF NOT EXISTS workspace.psychology_lab_dev;
CREATE SCHEMA IF NOT EXISTS workspace.psychology_lab_prod;

GRANT USE CATALOG ON CATALOG workspace TO `b4496147-c4f7-4554-93af-ab0f6942a28e`;
GRANT USE SCHEMA, CREATE TABLE, CREATE FUNCTION
ON SCHEMA workspace.psychology_lab_dev TO `b4496147-c4f7-4554-93af-ab0f6942a28e`;

GRANT USE CATALOG ON CATALOG workspace TO `21097cc4-115d-4bb4-9d4b-e6ca10cbc885`;
GRANT USE SCHEMA, CREATE TABLE, CREATE FUNCTION
ON SCHEMA workspace.psychology_lab_prod TO `21097cc4-115d-4bb4-9d4b-e6ca10cbc885`;

-- Landing volumes, READ VOLUME, and access to objects owned by other identities
-- are separate setup steps; this script does not upload data or grant admin.
