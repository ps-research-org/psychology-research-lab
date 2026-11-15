## Medallion namespaces

Production: `workspace.bronze.<table>`, `workspace.silver.<table>`, and
`workspace.gold.<view>`. Dev: `workspace.bronze_dev`, `workspace.silver_dev`, and
`workspace.gold_dev`. Layer prefixes are removed from table names.
See [migration and one-time setup](docs/medallion-migration.md) before deployment.

# Psychology Research Lab

A workspace for psychology research projects and reproducible data pipelines.

## Goals

- Investigate meaningful psychology research questions.
- Build reliable data pipelines with Python, SQL, and Databricks.
- Document research methods, engineering decisions, and results.

## Structure

```text
projects/                 Individual research projects
src/
├── notebooks/            Databricks job notebooks
│   └── helpers/          Shared Python helpers
└── sql/
    ├── ddl/
    │   ├── table/        Table definitions
    │   ├── view/         View definitions
    │   └── udf/          User-defined function definitions
    ├── tasks/            SQL executed by job tasks
    └── utils/            Shared ingestion and manifest SQL
test/                     Automated tests
docs/                     Research and technical documentation
data/                     Local data (excluded from Git)
```

## Getting started

This repository includes a Databricks deployment shell and a serverless smoke-test notebook. Research pipelines have not been added yet.

See [deployment setup](docs/deployment.md) for dev/prod identities, GitHub environment secrets, and first deployment. Deployment requires configured environment credentials and DATABRICKS_DEPLOY_ENABLED=true.

Keep credentials, personal information, and raw research data out of Git. Document each dataset's source and permitted use within its project.

## GitHub and deployment

Repository: https://github.com/ps-research-org/psychology-research-lab

Pull requests run offline validation. Branch pushes deploy dev; merges/pushes to `main` deploy prod. New table, view, and UDF DDL files are applied once per environment. See [create-only DDL deployment](docs/ddl-deployment.md).

See [dataset file layout](docs/data-layout.md) for the shared `raw/` and `labels/` convention.

See [validation and quarantine](docs/data-quality.md) for quality rules, audit queries, and safe recovery.

[Readable TEDS-D reporting view](docs/datasets/teds-d-readable-view.md): one row per episode with labels replacing category codes.

[Reporting view column names](docs/view-column-names.md): descriptive aliases and source-field mappings.
