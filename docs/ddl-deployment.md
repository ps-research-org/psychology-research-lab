# DDL changes

The deployment job scans `src/sql/ddl/{table,view,udf}` and records each path/type/name in the target environment's `_ddl_deployment_history`. New objects are created; missing recorded objects are recreated. Existing untracked objects are adopted without definition comparison.

| Change | Behavior |
| --- | --- |
| Changed view or SQL function | CREATE OR REPLACE |
| Appended table columns; old names/types/order identical | ALTER TABLE ADD COLUMNS |
| Removed/reordered columns or changed types | Fails; explicit migration required |
| Comments only | Receipt updates; live comments unchanged |
| Deleted source file | Existing object retained |

Use `CREATE ... IF NOT EXISTS IDENTIFIER(:catalog || '.' || :schema || '.name')` matching the containing folder. Add `-- depends-on: src/sql/ddl/...` for prerequisites. Default order is tables, functions, views, then path order; missing dependencies, cycles, and duplicate targets fail.

Only trusted SQL belongs here; policy checks are not a SQL sandbox. Each object and its receipt commit separately. Retry partial failures after inspection; no automatic deletion or rollback occurs. Renamed paths may adopt existing objects without checking drift. See [deployment](deployment.md) for triggers, credentials, and initial grants.
