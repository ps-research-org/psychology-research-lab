# TEDS-D 2024 research dataset assessment

## Decision

**Go for a descriptive, exploratory project.** TEDS-D 2024 supports a clear comparison of reported treatment discharge outcomes by referral source. It does not support claims that justice referral causes completion or a shorter/longer stay, nor does it represent all people who need or receive substance use treatment.

**Working question:** Among TEDS-D discharge records with a known referral source, how do recorded discharge reasons and length-of-stay categories differ between records referred through the court/criminal justice system (including DUI/DWI) and records with other known referral sources?

Report the seven discharge reasons separately. A secondary binary summary may compare `REASON = 1` (treatment completed) with all other known reasons, but label it “coded completion vs. other recorded discharge reason.” Do not call all other reasons treatment failure: they include transfer, incarceration, death, and other discontinuation. Present the LOS distribution as ordered categories; do not treat every code as an exact number of days.

## Release, unit, and coverage

- **Release:** Treatment Episode Data Set—Discharges (TEDS-D), 2024 Public Use File, study number DS0001, codebook version 1.0. The downloaded source is stored outside Git; the repository documents its ingestion under `docs/teds-ingestion.md`.
- **Universe:** 2024 discharges received and processed by SAMHSA through November 5, 2025. The codebook reports **1,284,867 records**. The codebook describes records linked to new admissions or transfers to treatment in another service type.
- **Unit of analysis:** A discharge record for a treatment episode/event, not a unique person. A person may contribute more than one record, and linked service records can represent transfers within care. Do not interpret CASEID as a person identifier or deduplicate records as people.
- **Coverage:** TEDS is assembled from state and jurisdiction administrative systems and attempts to cover admissions to publicly funded providers. Provider eligibility and reporting vary. The file is not a census of all U.S. treatment, clients, or treatment need; private/self-pay and some federal, hospital, and correctional services may be absent.
- **Release geography:** The codebook's STFIPS frequency table contains records for 46 states, the District of Columbia, and Puerto Rico. It contains no records for North Carolina, South Carolina, Washington, or West Virginia. This describes the PUF's observed geography; it does not establish why those jurisdictions have no records. Do not compare absolute jurisdiction counts as if reporting coverage were uniform. Recheck SAMHSA's current crosswalks before making jurisdiction-specific interpretations.
- **Weights:** The codebook states that variables and frequencies are unweighted. Use record counts and proportions among the analytic records; do not describe them as population estimates.

The official [TEDS-D 2024 PUF codebook](https://www.samhsa.gov/data/system/files/media-puf-file/TEDS-D-2024-DS0001-info-codebook_v1_0.pdf) and [SAMHSA TEDS data files page](https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles) are the governing release references. SAMHSA offers SAS, SPSS, Stata, R, and ASCII comma-delimited PUFs. This project uses the delimited file and a manually uploaded, immutable CSV in a Databricks Volume; the shared loader checks its checksum, header order, quoting, row width, and parsed row count before ingestion. The raw file is intentionally absent from this local checkout/Git, so its byte size and exact encoding are not asserted here; they are captured/validated at ingestion. The codebook is public domain and may be reproduced without permission; cite SAMHSA when using it.

## Population, exposure, and denominators

The initial analytic population is all rows in the 2024 TEDS-D PUF, one row per released discharge record. Do not add a “completed treatment only” eligibility filter: that would remove the outcome being studied.

| Concept | Operational definition |
|---|---|
| Justice referral | `PSOURCE = 7` (court/criminal justice/DUI/DWI). This category also includes civil commitment and several diversion/pretrial contexts; it is broader than incarceration or probation alone. |
| Other referral | `PSOURCE` in `1–6`. Preserve the individual source codes for descriptive breakdowns and sensitivity analyses; do not imply that they are one homogeneous group. |
| Unknown referral | `PSOURCE = -9`. Exclude from the justice-versus-other contrast, but count and report it in the flow/missingness summary. |
| Discharge reason | `REASON` codes `1–7`. Report each category. For the optional binary summary, numerator is `REASON = 1`; denominator is records with `REASON` in `1–7` in the referral group. Report missing/invalid reason records separately. |
| Length of stay | `LOS = 1–30` are exact day counts; `31–37` are interval codes (31–45, 46–60, 61–90, 91–120, 121–180, 181–365, >365 days). For the primary comparison, show the category distribution among nonmissing valid LOS records in each referral group and state the denominator. Do not convert interval codes to exact days or midpoint estimates. |

For every outcome, show `n` and the outcome-specific denominator by referral group. Exclude `-9`/unknown outcome values only from that outcome’s denominator, not from unrelated analyses. Keep invalid codes distinct from documented missing codes during quality review. Give the all-record count and the counts excluded for unknown referral, unknown reason, and unknown LOS so readers can see how the analytic samples differ.

`DETCRIM` further distinguishes justice referrals (court, probation/parole, legal entity, diversion, prison, DUI/DWI, other). It is applicable only when `PSOURCE = 7`; analyze it as a nested descriptive breakdown, not as a variable populated for non-justice referrals.

## Candidate variable map and analysis plan

The accompanying [`teds-d-variable-map.csv`](../teds-d-variable-map.csv) lists the primary exposure, outcomes, candidate stratifiers/covariates, their timing, and limitations. All code meanings must be taken from the release codebook / ingested mapping tables rather than guessed from names.

Start with unweighted counts, percentages, missingness, and cross-tabulations of referral group by `REASON` and `LOS`. Stratify or standardize descriptively by discharge service setting (`SERVICES_D`) and primary substance (`SUB1`) if cell sizes permit. Candidate adjustment variables include age category, sex, race/ethnicity, prior treatment, and admission service setting, but define a causal diagram and estimand before fitting adjusted models. These variables may be incomplete, coarsened, inconsistently reported, or measured at admission; adjustment alone will not remove selection or unmeasured confounding. Avoid overinterpreting small cells and suppress or aggregate where disclosure risk requires it.

The main reported completion estimate is a within-group descriptive proportion. Any regression is exploratory and should use an outcome specification appropriate to the categories (for example, multinomial discharge reason or a clearly justified binary completion indicator, and an ordinal/categorical LOS model). Report both unadjusted results and any adjusted model with explicit denominators, missingness, and model assumptions.

## Feasibility and research fit

**Data feasibility is high.** The release has a large record count, includes referral source, discharge reason, and LOS, and is already represented in the project’s Bronze/Silver ingestion design and codebook mappings. The codebook provides release-level frequencies for all key fields. For example, it reports 278,988 justice-source records (21.7%), 123,449 records with unknown referral (9.6%), 614,138 treatment-completion records (47.8%), and 218,164 transfers (17.0%), out of 1,284,867. These are reference totals for reconciling the ingested file, not research estimates for the comparison. Since the raw CSV is in the Databricks Volume and not this checkout, the published counts are documented reconciliation targets; this assessment does not claim a new local scan of raw records.

**Research feasibility is moderate.** The topic connects to access, mandated/coerced treatment, continuity of care, and inequities in behavioral health service systems. For a clinical psychology doctoral application, frame it as an exploratory study of treatment-system records and identify the limits of TEDS-D for psychological mechanisms, diagnoses, treatment quality, and person-level outcomes. A stronger proposal would ground the question in a specific clinical or behavioral theory and distinguish mandated referral from justice involvement more broadly.

## Limitations and interpretation rules

1. **Administrative records, not people or a cohort.** Repeated discharges may occur for one person; records can be service-specific and transfers may link records. No person-level longitudinal outcome is established by this PUF.
2. **Selection and incomplete coverage.** Entry into the observed system depends on treatment access, public funding, eligible providers, state reporting rules, and referral practices. Findings describe observed TEDS-D records, not the causal effect of referral or outcomes among all people with substance use needs.
3. **State comparability.** State and jurisdiction definitions, provider inclusion, facility coverage, and reporting practices differ. Absolute state counts are not comparable measures of prevalence or performance.
4. **Construct overlap.** `PSOURCE = 7` includes court/criminal justice, DUI/DWI, and civil commitment; it is not a clean measure of incarceration, legal coercion, or probation. Report this breadth and use `DETCRIM` only for the nested justice subset.
5. **Discharge reason is not a simple success/failure scale.** “Other” codes include administrative loss of contact, facility termination, transfer, incarceration, death, and other reasons. Transfer is continuation of treatment, not necessarily an adverse outcome.
6. **LOS is partly grouped.** Values above 30 are ranges. It is also affected by service type and discharge/transfer practices, so compare distributions and stratify by service setting.
7. **Missingness and measurement.** `-9` combines missing, unknown, not collected, or invalid; it does not identify why data are absent. Self-reported or administrative fields can be misclassified, and optional fields may vary by state.
8. **Disclosure protection and revision.** Public-use age is grouped (including ages 12–14 together and ages 65+ top-coded), and SAMHSA applies data swapping. The 2024 file reflects submissions processed through November 5, 2025 and may differ from later releases.

## Engineering feasibility and go/no-go

Keep the original PUF and codebook in the Databricks landing Volume; do not commit them to Git. The existing pipeline approach is suitable: checksum and manifest the source file, ingest source fields as strings to Bronze, then cast to typed Silver and validate against the codebook mappings. Preserve `-9` in the source-compatible Silver columns and derive missingness/analysis flags in a separate view or analysis layer. Compare row count and key frequency distributions with the codebook before analysis. A data-quality pass should verify source-column order, valid code domains, justice-only `DETCRIM`, and the release-level totals above.

**Go** for a descriptive 2024 PUF analysis after row-count/frequency reconciliation in Databricks. **No-go** for causal language, person-level claims, national prevalence estimates, or state rankings from this single public-use release.

## References

- Substance Abuse and Mental Health Services Administration. (2026). *Treatment Episode Data Set—Discharges (TEDS-D), 2024: Public Use File Codebook* (DS0001, v1.0). [Codebook PDF](https://www.samhsa.gov/data/system/files/media-puf-file/TEDS-D-2024-DS0001-info-codebook_v1_0.pdf).
- SAMHSA. [TEDS data files](https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set/datafiles).
- SAMHSA. [TEDS overview and data limitations](https://www.samhsa.gov/data/data-we-collect/teds-treatment-episode-data-set-teds).
