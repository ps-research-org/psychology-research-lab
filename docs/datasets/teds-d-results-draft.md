# Exploratory results draft

Historical dev query output for the 2024 v1.0 snapshot; refresh from a selected release/checksum before publication. These referral/completion figures were previously recorded during review, not recomputed by this documentation change. [Real-data workflow 43628775933](https://github.com/ps-research-org/psychology-research-lab/actions/runs/43628775933) independently confirms the 1,284,867-row ingestion total, 522 label mappings, and a zero-row-addition repeat; its logs do not contain the referral cross-tabulations. The exact report checksum was not recorded here, so these figures remain historical and provisional.

| Referral | Records | Completed | Completion among valid reasons |
| --- | ---: | ---: | ---: |
| Justice | 278,988 | 130,693 | 46.85% |
| Other known | 882,430 | 390,735 | 44.28% |
| Unknown | 123,449 | 92,710 | 75.10% |
| Total | 1,284,867 | 614,138 | — |

All records in this output had valid reason and LOS codes. Unknown referral remains in flow reporting, outside the primary contrast. The justice-versus-other difference is 2.57 percentage points, unadjusted and descriptive. It does not establish a referral effect or treatment quality.

Before finalizing: refresh all seven discharge categories, ordered LOS distributions, individual referral pathways, denominators, and suppression status. Identify exact release/checksum and obtain methods review. See [methods and limits](assessments/teds-d-assessment.md) and [reporting views](teds-d-referral-outcomes.md).

## Reproduce and finish the draft

In the Databricks SQL editor, inspect available snapshots before choosing one:

```sql
SELECT _source_release AS source_release, _source_sha256 AS source_sha256,
       COUNT(*) AS discharge_records
FROM workspace.silver_dev.teds_d
GROUP BY _source_release, _source_sha256
ORDER BY source_release, source_sha256;
```

Set named query parameters `source_release` and `source_sha256` to that exact snapshot, then run:

```sql
SELECT *
FROM workspace.gold_dev.teds_d_referral_denominators
WHERE source_release = :source_release AND source_sha256 = :source_sha256
ORDER BY comparison_group;

SELECT *
FROM workspace.gold_dev.teds_d_referral_outcomes
WHERE source_release = :source_release AND source_sha256 = :source_sha256
ORDER BY comparison_group, outcome_variable, outcome_code;

SELECT *
FROM workspace.gold_dev.teds_d_referral_source_outcomes
WHERE source_release = :source_release AND source_sha256 = :source_sha256
ORDER BY referral_source_code, outcome_variable, outcome_code;
```

For production, deliberately select the production snapshot and substitute `silver`/`gold` for `silver_dev`/`gold_dev`. Retain the output release/checksum, execution date, query/run links, reporting status, and valid/missing denominators. Check source and quality receipts for the same snapshot; a green deployment alone does not validate its data.

**Still pending before publication:** refresh the full discharge-reason and ordered LOS distributions plus each referral pathway, reconcile denominators and suppression, replace historical figures with traceable output, and request [mentor feedback](assessments/teds-d-assessment.md#mentor-feedback-questions). No new detailed findings are claimed here. This satisfies a methods/results *draft*, not a final research report.
