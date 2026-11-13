# Psychology Research Lab

A workspace for psychology research projects and reproducible data pipelines.

## Goals

- Investigate meaningful psychology research questions.
- Build reliable data pipelines with Python, SQL, and Databricks.
- Document research methods, engineering decisions, and results.

## Structure

```text
projects/   Individual research projects
src/        Shared pipeline code
notebooks/  Exploratory analysis and Databricks notebooks
sql/        SQL transformations and analysis queries
docs/       Research plans and technical documentation
tests/      Tests for shared code and pipelines
data/       Local data (excluded from Git)
```

## Getting started

This repository is an initial project shell. No dependencies or research projects have been added yet.

Keep credentials, personal information, and raw research data out of Git. Document each dataset's source and permitted use within its project.

## Connect to GitHub

Create an empty repository named `psychology-research-lab` on GitHub. Do not initialize it with a README, license, or .gitignore, since this local repository already has initial files.

Then, from this directory, run the following, replacing `YOUR_USERNAME`:

```sh
git remote add origin https://github.com/YOUR_USERNAME/psychology-research-lab.git
git push -u origin main
```

Authenticate through your configured Git credential manager or GitHub-supported authentication method when prompted.
