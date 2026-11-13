# Psychology Research Lab

A workspace for psychology research projects and reproducible data pipelines.

## Goals

- Investigate meaningful psychology research questions.
- Build reliable data pipelines with Python, SQL, and Databricks.
- Document research methods, engineering decisions, and results.

## Structure

```text
projects/   Individual research projects
src/        Pipeline code and SQL
└── sql/
    ├── ddl/
    │   ├── table/  Table definitions
    │   ├── view/   View definitions
    │   └── udf/    User-defined function definitions
    └── tasks/      SQL executed by job tasks
notebooks/  Exploratory analysis and Databricks notebooks
docs/       Research plans and technical documentation
tests/      Tests for shared code and pipelines
data/       Local data (excluded from Git)
```

## Getting started

This repository includes a Databricks deployment shell and a serverless smoke-test notebook. Research pipelines have not been added yet.

See [deployment setup](docs/deployment.md) for dev/prod identities, GitHub environment secrets, and first deployment. Deployment remains disabled until authentication is configured.

Keep credentials, personal information, and raw research data out of Git. Document each dataset's source and permitted use within its project.

## GitHub and deployment

Repository: https://github.com/ps-research-org/psychology-research-lab

Pull requests run offline validation. Once deployment credentials are configured, pushes to `main` deploy and smoke-test dev. Manually dispatch the same workflow to promote a commit through dev to prod.
