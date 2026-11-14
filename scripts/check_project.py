"""Check Python syntax and validate YAML against official CLI bundle schema offline."""
import argparse
import ast
import json
from pathlib import Path
import jsonschema
import regex
import yaml

ROOT = Path(__file__).resolve().parents[1]
p = argparse.ArgumentParser()
p.add_argument("--bundle-schema", required=True, type=Path)
a = p.parse_args()
for directory in ("src", "scripts", "test"):
    for path in (ROOT / directory).rglob("*.py"):
        ast.parse(path.read_text(), filename=str(path))
bundle = yaml.safe_load((ROOT / "databricks.yml").read_text())
merged = dict(bundle)
for pattern in bundle.get("include", []):
    for path in ROOT.glob(pattern):
        part = yaml.safe_load(path.read_text())
        for kind, resources in part.get("resources", {}).items():
            existing = merged.setdefault("resources", {}).setdefault(kind, {})
            if existing.keys() & resources.keys():
                raise ValueError("Duplicate bundle resource key")
            existing.update(resources)
        # Notebook paths resolve relative to the declaring resource YAML file.
        for job in part.get("resources", {}).get("jobs", {}).values():
            for task in job.get("tasks", []):
                notebook = task.get("notebook_task", {}).get("notebook_path")
                if notebook and not (path.parent / notebook).is_file():
                    raise ValueError(f"Missing notebook referenced by {path}: {notebook}")
                sql_file = task.get("notebook_task", {}).get("base_parameters", {}).get("sql_file")
                if sql_file and not (ROOT / sql_file).is_file():
                    raise ValueError(f"Missing SQL task referenced by {path}: {sql_file}")
# The official schema contains Unicode \p{L}/\p{N} patterns unsupported by
# Python's standard re module. Use regex for those patterns without altering them.
def unicode_pattern(validator, pattern, instance, schema):
    if isinstance(instance, str) and not regex.search(pattern, instance):
        yield jsonschema.ValidationError(f"{instance!r} does not match {pattern!r}")

schema = json.loads(a.bundle_schema.read_text())
validator_type = jsonschema.validators.extend(
    jsonschema.validators.validator_for(schema), {"pattern": unicode_pattern}
)
validator_type(schema).validate(merged)
# BaseLoader preserves 'on' as a string (PyYAML SafeLoader applies YAML 1.1 bool rules).
for path in (ROOT / ".github/workflows").glob("*.yml"):
    workflow = yaml.load(path.read_text(), Loader=yaml.BaseLoader)
    if not workflow.get("on") or not workflow.get("jobs"):
        raise ValueError(f"Invalid workflow structure: {path}")
print("Python syntax, workflow YAML, and official bundle schema checks passed.")
