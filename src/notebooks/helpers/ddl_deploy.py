"""Deploy DDL changes safely. No third-party runtime dependencies."""
import hashlib
import re
from pathlib import Path

KINDS = {"table": "TABLE", "view": "VIEW", "udf": "FUNCTION"}
TARGET = re.compile(
    r"^CREATE\s+(TABLE|VIEW|FUNCTION)\s+IF\s+NOT\s+EXISTS\s+"
    r"IDENTIFIER\s*\(\s*:catalog\s*\|\|\s*'\.'\s*\|\|\s*:(schema|bronze_schema|silver_schema|gold_schema)"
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


def _split_top_level(value):
    """Split comma-separated SQL fragments outside nested types and quoted text."""
    parts, chars = [], []
    parens = angles = 0
    quote = None
    i = 0
    while i < len(value):
        char = value[i]
        if quote:
            chars.append(char)
            if char == "\\" and i + 1 < len(value):
                i += 1
                chars.append(value[i])
            elif char == quote:
                if i + 1 < len(value) and value[i + 1] == quote:
                    i += 1
                    chars.append(value[i])
                else:
                    quote = None
        elif char in "'\"`":
            quote = char
            chars.append(char)
        elif char == "(":
            parens += 1
            chars.append(char)
        elif char == ")":
            parens -= 1
            chars.append(char)
        elif char == "<":
            angles += 1
            chars.append(char)
        elif char == ">":
            angles -= 1
            chars.append(char)
        elif char == "," and parens == 0 and angles == 0:
            parts.append("".join(chars).strip())
            chars = []
        else:
            chars.append(char)
        i += 1
    if quote or parens != 0 or angles != 0:
        raise ValueError("Malformed table column definitions")
    if "".join(chars).strip():
        parts.append("".join(chars).strip())
    return parts


def _table_columns(statement):
    """Extract ordered (name, type, SQL fragment) columns from a CREATE TABLE."""
    match = TARGET.match(statement)
    if not match:
        raise ValueError("Cannot parse CREATE TABLE target")
    start = statement.find("(", match.end())
    if start < 0:
        raise ValueError("CREATE TABLE has no column list")
    depth = 0
    quote = None
    end = None
    i = start
    while i < len(statement):
        char = statement[i]
        if quote:
            if char == "\\":
                i += 1
            elif char == quote:
                if i + 1 < len(statement) and statement[i + 1] == quote:
                    i += 1
                else:
                    quote = None
        elif char in "'\"`":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                end = i
                break
        i += 1
    if end is None:
        raise ValueError("Unterminated CREATE TABLE column list")
    columns = []
    for fragment in _split_top_level(statement[start + 1:end]):
        column = re.match(r"^\s*(`[^`]+`|[A-Za-z_][A-Za-z0-9_]*)\s+", fragment)
        if not column:
            raise ValueError(f"Unsupported table column definition: {fragment}")
        name = column[1].strip("`")
        pos = column.end()
        type_start = pos
        parens = angles = 0
        quote = None
        while pos < len(fragment):
            char = fragment[pos]
            if quote:
                if char == quote:
                    quote = None
            elif char in "'\"`":
                quote = char
            elif char == "(":
                parens += 1
            elif char == ")":
                parens -= 1
            elif char == "<":
                angles += 1
            elif char == ">":
                angles -= 1
            elif char.isspace() and parens == 0 and angles == 0:
                break
            pos += 1
        dtype = fragment[type_start:pos].strip()
        if not dtype:
            raise ValueError(f"Missing type for table column: {name}")
        columns.append((name, dtype, fragment.strip()))
    return columns


def _describe_columns(spark, full_name):
    rows = spark.sql(f"DESCRIBE TABLE `{full_name.replace('.', '`.`')}`").collect()
    columns = []
    for row in rows:
        name = getattr(row, "col_name", row[0] if isinstance(row, (tuple, list)) else None)
        dtype = getattr(row, "data_type", row[1] if isinstance(row, (tuple, list)) and len(row) > 1 else None)
        if not name or name.startswith("#") or not dtype:
            break
        columns.append((str(name), str(dtype)))
    return columns


def _canonical_type(dtype):
    return re.sub(r"\s+", "", str(dtype)).upper()


def _reconcile_table(spark, entry, full_name):
    desired = _table_columns(entry["sql"])
    current = _describe_columns(spark, full_name)
    if not current:
        raise RuntimeError(f"Could not read the existing schema for {full_name}; refusing to alter it")
    current_names = [name.lower() for name, _ in current]
    desired_names = [name.lower() for name, _, _ in desired]
    if desired_names[:len(current_names)] != current_names:
        raise RuntimeError(
            f"Unsafe table DDL change for {full_name}: existing columns were removed, reordered, or new columns were not appended. "
            "Use an explicit migration for destructive or reordering changes."
        )
    for (actual_name, actual_type), (wanted_name, wanted_type, _) in zip(current, desired):
        if actual_name.lower() != wanted_name.lower() or _canonical_type(actual_type) != _canonical_type(wanted_type):
            raise RuntimeError(
                f"Unsafe table DDL change for {full_name}.{wanted_name}: existing type/name changes require an explicit migration."
            )
    additions = desired[len(current_names):]
    if additions:
        definitions = ", ".join(column[2] for column in additions)
        spark.sql(f"ALTER TABLE `{full_name.replace('.', '`.`')}` ADD COLUMNS ({definitions})").collect()
        return "updated"
    return "updated_no_schema_change"


def _replace_statement(statement, kind):
    return re.sub(
        rf"^CREATE\s+{kind}\s+IF\s+NOT\s+EXISTS",
        f"CREATE OR REPLACE {kind}", statement, count=1, flags=re.I,
    )


def plan(root):
    root = Path(root)
    files = {}
    objects = set()
    for folder, kind in KINDS.items():
        for path in sorted((root / "src/sql/ddl" / folder).rglob("*.sql")):
            relative = path.relative_to(root).as_posix()
            sql = path.read_text()
            parts = statements(sql)
            if not parts: raise ValueError(f"Empty DDL file: {relative}")
            dependencies = re.findall(r"^--\s*depends-on:\s*(\S+)\s*$", sql, re.M)
            entries = []
            for statement in parts:
                match = TARGET.match(statement)
                if not match or match[1].upper() != kind:
                    raise ValueError(f"{relative}: every statement must be CREATE {kind} IF NOT EXISTS IDENTIFIER(:catalog || '.' || :<layer>_schema || '.name')")
                name = match[3]
                schema_parameter = match[2]
                namespace = "function" if kind == "FUNCTION" else "relation"
                key = (namespace, schema_parameter, name.lower())
                if key in objects: raise ValueError(f"Duplicate target object: {name}")
                if name.lower() == "_ddl_deployment_history": raise ValueError("Reserved deployment history name")
                objects.add(key)
                entries.append(dict(path=relative, kind=kind, name=name, schema_parameter=schema_parameter, sql=statement,
                                    sha256=hashlib.sha256(sql.encode()).hexdigest()))
            files[relative] = dict(entries=entries, dependencies=dependencies)
    ordered, visiting, visited = [], set(), set()
    def visit(path):
        if path in visited: return
        if path not in files: raise ValueError(f"Missing DDL dependency: {path}")
        if path in visiting: raise ValueError(f"Cyclic DDL dependency: {path}")
        visiting.add(path)
        for dep in files[path]["dependencies"]: visit(dep)
        visiting.remove(path); visited.add(path); ordered.extend(files[path]["entries"])
    for path in files: visit(path)
    return ordered


def apply(spark, root, catalog, schema, commit, schemas=None):
    bindings = {"schema": schema, **(schemas or {})}
    for value in (catalog, *bindings.values()):
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
            raise ValueError("Catalog/schema must be simple SQL identifiers")
    entries = plan(root)  # Validate every file before any remote mutation.
    layer_values = [bindings[k] for k in ("bronze_schema", "silver_schema", "gold_schema") if k in bindings]
    if len(set(layer_values)) != len(layer_values):
        raise ValueError("Medallion layers must use distinct schemas")
    for parameter in {entry["schema_parameter"] for entry in entries}:
        if parameter not in bindings:
            raise ValueError(f"Missing schema binding: {parameter}")
    for target_schema in set(bindings.values()):
        spark.sql(f"DESCRIBE SCHEMA `{catalog}`.`{target_schema}`").collect()
    namespace = f"`{catalog}`.`{schema}`"
    history = f"{namespace}.`_ddl_deployment_history`"
    spark.sql(f"""CREATE TABLE IF NOT EXISTS {history} (
        file_path STRING, file_sha256 STRING, object_kind STRING, object_name STRING,
        commit_sha STRING, status STRING, recorded_at TIMESTAMP
    ) USING DELTA""")
    applied = {(r.file_path, r.object_kind, r.object_name.lower()): r.file_sha256
               for r in spark.sql(f"SELECT file_path, file_sha256, object_kind, object_name FROM {history}").collect()}
    result = []
    for entry in entries:
        target_schema = bindings[entry["schema_parameter"]]
        object_name = entry["name"] if entry["schema_parameter"] == "schema" else f"{target_schema}.{entry['name']}"
        receipt_key = (entry["path"], entry["kind"], object_name.lower())
        previously_applied = receipt_key in applied
        changed = previously_applied and applied[receipt_key] != entry["sha256"]
        full_name = f"{catalog}.{target_schema}.{entry['name']}"
        exists = (spark.catalog.functionExists(full_name) if entry["kind"] == "FUNCTION"
                  else spark.catalog.tableExists(full_name))
        # History records prior success; it does not guarantee an object still exists.
        if previously_applied and not changed and exists:
            result.append(dict(path=entry["path"], name=entry["name"], status="skipped_applied"))
            continue
        if changed and exists and entry["kind"] == "TABLE":
            status = _reconcile_table(spark, entry, full_name)
        elif changed and exists:
            statement = _replace_statement(entry["sql"], entry["kind"])
            spark.sql(statement, args={"catalog": catalog, **bindings}).collect()
            status = "replaced"
        elif not exists:
            spark.sql(entry["sql"], args={"catalog": catalog, **bindings}).collect()
            status = "created" if not previously_applied else "recreated_missing"
        else:
            status = "adopted_existing"
        # If creation succeeded but history failed on an earlier run, adopt on retry.
        spark.sql(f"""INSERT INTO {history} VALUES
            (:path, :checksum, :kind, :name, :commit, :status, current_timestamp())""",
            args={"path":entry["path"], "checksum":entry["sha256"], "kind":entry["kind"],
                  "name":object_name, "commit":commit, "status":status})
        applied[receipt_key] = entry["sha256"]
        result.append(dict(path=entry["path"], name=entry["name"], status=status))
    return result
