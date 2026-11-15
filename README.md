# Psychology Research Lab

A workspace for clinically relevant psychology research and reproducible data engineering. The first project analyzes the SAMHSA Treatment Episode Data Set—Discharges (TEDS-D), 2024 Public Use File, with a descriptive focus on referral source and discharge outcomes.

## Current project

The TEDS-D pipeline lands immutable source files in a Unity Catalog Volume, loads raw CSV and codebook mappings into Bronze, validates and types data into Silver, and publishes descriptive Gold views.

- [Research assessment, methods, and limitations](docs/datasets/assessments/teds-d-assessment.md)
- [Results draft](docs/datasets/teds-d-results-draft.md)
- [Readable TEDS-D view](docs/datasets/teds-d-readable-view.md)
- [Referral outcome views](docs/datasets/teds-d-referral-outcomes.md)
- [Engineering demo guide](docs/demos/teds-d-pipeline-demo.md)

## Run and operate

- [Databricks deployment setup](docs/deployment.md)
- [Medallion schemas and one-time workspace setup](docs/medallion-migration.md)
- [TEDS-D acquisition workflow](docs/teds-acquisition.md)
- [TEDS-D ingestion and provenance](docs/teds-ingestion.md)
- [Reusable Bronze loader](docs/bronze-ingestion-helper.md)
- [Silver ingestion and typing](docs/silver-ingestion.md)
- [Validation, quarantine, and recovery](docs/data-quality.md)
- [DDL deployment](docs/ddl-deployment.md)

Branches deploy to the dev target; main deploys to prod. Pull requests run offline checks. TEDS ingestion is manually triggered. The two targets use separate schemas, service principals, and landing Volumes in one Databricks Free Edition workspace; this is logical environment separation, not separate account-level isolation.

## Repository layout

```text
projects/                 Individual research projects
src/
├── notebooks/            Databricks job notebooks and shared helpers
├── quality/              Dataset validation rules
└── sql/
    ├── ddl/              Tables, views, and UDFs
    ├── tasks/             SQL run by job tasks
    └── utils/             Shared ingestion SQL
scripts/                  Repository and acquisition utilities
test/                     Automated tests
docs/                     Research methods and technical runbooks
data/                     Local source data; raw files are excluded from Git
```

## Research and data practices

TEDS-D rows represent discharge records, not unique people. The PUF is unweighted and does not support causal claims about referral source and treatment outcomes. Use counts and outcome-specific denominators, preserve unknown categories, and report the data coverage and limitations.

Keep credentials and raw research files out of Git. Each source snapshot records its URL, release label, retrieval timestamp when known, SHA-256 checksum, file size, row counts, and ingestion receipt. See the dataset assessment and acquisition/ingestion guides before adding another release.
