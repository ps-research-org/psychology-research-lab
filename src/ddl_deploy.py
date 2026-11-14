"""Create-only DDL deployment. No third-party runtime dependencies."""
import hashlib
import re
from pathlib import Path

KINDS = {"table": "TABLE", "view": "VIEW", "udf": "FUNCTION"}
TARGET = re.compile(
    r"^CREATE\s+(TABLE|VIEW|FUNCTION)\s+IF\s+NOT\s+EXISTS\s+"
    r"IDENTIFIER\s*\(\s*:catalog\s*\|\|\s*'\.'\s*\|\|\s*:schema"
    r"\s*\|\|\s*'\.([A-Za-z_][A-Za-z0-9_]*)'\s*\)", re.I)


def statements(sql):
    """Split on semicolons outside SQL strings/comments and dollar-quoted bodies."""
    parts, chars = [], []
    i = 0
    while i < len(sql):
        if sql.startswith("--", i):
            end = sql.find("\n", i)
            i = len(sql) if end < 0 else end
            chars.append(" ")
        elif sql.startswith("/*", i):
            depth = 1
            i += 2
            while i < len(sql) and depth:
                if sql.startswith("/*", i): depth += 1; i += 2
                elif sql.startswith("*/", i): depth -= 1; i += 2
                else: i += 1
            if depth: raise ValueError("Unterminated SQL comment")
            chars.append(" ")
        elif sql[i] in "'\"`":
            quote = sql[i]
            start = i
            i += 1
            while i < len(sql):
                if sql[i] == "\\": i += 2; continue
                if sql[i] == quote:
                    i += 1
                    if i < len(sql) and sql[i] == quote: i += 1; continue
                    break
                i += 1
            else: raise ValueError("Unterminated quoted SQL value")
            chars.append(sql[start:i])
        elif sql.startswith("$$", i):
            end = sql.find("$$", i + 2)
            if end < 0: raise ValueError("Unterminated dollar-quoted body")
            chars.append(sql[i:end + 2]); i = end + 2
        elif sql[i] == ";":
            if "".join(chars).strip(): parts.append("".join(chars).strip())
            chars = []; i += 1
        else:
            chars.append(sql[i]); i += 1
    if "".join(chars).strip(): parts.append("".join(chars).strip())
    return parts


def plan(root):
    root = Path(root)
    entries = {}
    objects = set()
    for folder, kind in KINDS.items():
        for path in sorted((root / "src/sql/ddl" / folder).rglob("*.sql")):
            relative = path.relative_to(root).as_posix()
            sql = path.read_text()
            parts = statements(sql)
            match = TARGET.match(parts[0]) if len(parts) == 1 else None
            if not match or match[1].upper() != kind:
                raise ValueError(f"{relative}: require one CREATE {kind} IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.name') statement")
            name = match[2]
            namespace = "function" if kind == "FUNCTION" else "relation"
            key = (namespace, name.lower())
            if key in objects: raise ValueError(f"Duplicate target object: {name}")
            if name.lower() == "_ddl_deployment_history": raise ValueError("Reserved deployment history name")
            objects.add(key)
            dependencies = re.findall(r"^--\s*depends-on:\s*(\S+)\s*$", sql, re.M)
            entries[relative] = dict(path=relative, kind=kind, name=name, sql=sql,
                                     sha256=hashlib.sha256(sql.encode()).hexdigest(), dependencies=dependencies)
    ordered, visiting, visited = [], set(), set()
    def visit(path):
        if path in visited: return
        if path not in entries: raise ValueError(f"Missing DDL dependency: {path}")
        if path in visiting: raise ValueError(f"Cyclic DDL dependency: {path}")
        visiting.add(path)
        for dep in entries[path]["dependencies"]: visit(dep)
        visiting.remove(path); visited.add(path); ordered.append(entries[path])
    for path in entries: visit(path)
    return ordered


def apply(spark, root, catalog, schema, commit):
    for value in (catalog, schema):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
            raise ValueError("Catalog/schema must be simple SQL identifiers")
    entries = plan(root)  # Validate every file before any remote mutation.
    namespace = f"`{catalog}`.`{schema}`"
    spark.sql(f"DESCRIBE SCHEMA {namespace}").collect()  # One-time schema provisioning is an admin task.
    history = f"{namespace}.`_ddl_deployment_history`"
    spark.sql(f"""CREATE TABLE IF NOT EXISTS {history} (
        file_path STRING, file_sha256 STRING, object_kind STRING, object_name STRING,
        commit_sha STRING, status STRING, recorded_at TIMESTAMP
    ) USING DELTA""")
    applied = {r.file_path: r.file_sha256 for r in spark.sql(f"SELECT file_path, file_sha256 FROM {history}").collect()}
    result = []
    for entry in entries:
        if entry["path"] in applied:
            status = "skipped_modified" if applied[entry["path"]] != entry["sha256"] else "skipped_applied"
            result.append(dict(path=entry["path"], status=status))
            continue
        full_name = f"{catalog}.{schema}.{entry['name']}"
        exists = (spark.catalog.functionExists(full_name) if entry["kind"] == "FUNCTION"
                  else spark.catalog.tableExists(full_name))
        if not exists:
            spark.sql(entry["sql"], args={"catalog": catalog, "schema": schema}).collect()
        # If creation succeeded but history failed on an earlier run, adopt on retry.
        status = "adopted_existing" if exists else "created"
        spark.sql(f"""INSERT INTO {history} VALUES
            (:path, :checksum, :kind, :name, :commit, :status, current_timestamp())""",
            args={"path":entry["path"], "checksum":entry["sha256"], "kind":entry["kind"],
                  "name":entry["name"], "commit":commit, "status":status})
        result.append(dict(path=entry["path"], status=status))
    return result
