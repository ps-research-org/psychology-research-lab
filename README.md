# Psychology Research Lab

Reproducible data pipelines and descriptive psychology research. The first project uses SAMHSA's 2024 Treatment Episode Data Set—Discharges (TEDS-D).

The Databricks job discovers the current 2024 CSV bundle and codebook, lands immutable files, loads string Bronze, validates typed Silver, and exposes Gold reporting views. Shared loaders live in `src/notebooks/helpers/`; TEDS acquisition lives in `src/notebooks/teds/`. Dataset validation settings live in `config/data_quality/`.

Job YAML and entry notebooks use matching folders: `deployment/` for DDL application, `validation/` for smoke and synthetic checks, and `teds/` for dataset acquisition and jobs.

- [Deployment and environments](docs/deployment.md)
- [Source discovery and acquisition](docs/teds-acquisition.md)
- [Ingestion, validation, and recovery](docs/teds-ingestion.md)
- [DDL changes](docs/ddl-deployment.md)
- [Research methods](docs/datasets/assessments/teds-d-assessment.md)
- [Reporting views](docs/datasets/teds-d-referral-outcomes.md)
- [Exploratory results](docs/datasets/teds-d-results-draft.md)
- [Column reference](docs/view-column-names.md)

Feature pushes deploy to shared dev; main deploys to prod. Ingestion runs on demand. Raw data and credentials stay outside Git. Discharge records are not unique people; results are unweighted and descriptive.
