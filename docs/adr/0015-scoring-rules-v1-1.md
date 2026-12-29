# 0015. Scoring rules v1.1: one piece of evidence, one score

**Status:** Accepted
**Date:** 2026-12-24
**Deciders:** Jean Ceugniet
**Sources:** design discussion of 2026-12-24, latest scoring run of the 10 portfolio repositories, [Quality Framework](../quality-framework.md)

## Context

Reviewing the implemented criteria before adding new ones showed two defects in
the way existing scores are computed:

- **The same evidence is counted twice.** The framework calls these pairs "not
  double-weighted", but nothing in the code enforces it: both criteria carry
  their full weight. 1.2 and 8.2 give the same score on all 10 repositories;
  2.3 and 5.1 report the same 37 findings; 4.5 and 7.3 both score the same
  hadolint output.
- **Only the worst severity counts.** In 4.1, 4.3, 4.4 and 4.5, one HIGH
  finding and sixteen HIGH findings give the same score, so fixing fifteen of
  them changes nothing. LOW and MEDIUM share the same band. 2.3 (worst function
  only) and 4.2 (one confirmed secret or ten) have the same defect.

## Decision

### Graduated severity score (2.3, 4.1, 4.2, 4.3, 4.4, 4.5)

The worst item sets a range; the number of items to fix places the score in it.

| Worst severity | Worst complexity (2.3) | Highest score | Lower bound (never reached) |
|---|---|---|---|
| LOW | 11 to 20 | 8 | 6 |
| MEDIUM | 21 to 30 | 6 | 4 |
| HIGH | 31 to 40 | 4 | 2 |
| CRITICAL | 41 and above | 2 | 0 |

- `n = 0`: the score is 10. The formula does not apply (it would give 10.67).
- `n >= 1`: `score = highest - 2 * (n - 1) / (n + 3)`. One item gives the highest
  score, five items the middle of the range.

`n` counts every severity and leaves out false positives. Its unit is what has to be fixed:

| Criterion | Unit of `n` |
|---|---|
| 2.3 Cyclomatic complexity | function above 10; the worst tool result sets the score, as before |
| 4.1 Dependency vulnerabilities | vulnerable package with an available fix, per sub-project |
| 4.2 Secrets in tracked history | confirmed secret, always in the CRITICAL range |
| 4.3 SAST findings | each occurrence |
| 4.4 Container image vulnerabilities | package with an available fix, per image |
| 4.5 Dockerfile hardening | each hadolint finding |

In 4.1 and 4.4, vulnerabilities without an upstream fix stay out of `n` and of the
worst severity; when only those remain, the score is 8 whatever their number (already
the rule in 4.4). In 4.2, hits held as probable false positives keep the same fixed 8
when no secret is confirmed.
A criterion with no usable evidence (no Dockerfile, failed tool) stays unscored:
it is never read as `n = 0`.

### One piece of evidence, one score

- **8.2 refers to 1.2, and 7.3 refers to 4.5.** The referring criterion stays
  visible in the report, with no weight, score or finding of its own.
- **5.1 stops repeating 2.3.** It only counts functions that are both complex and
  in a file that changes often (git churn). 2.3 answers "is there code that is too
  complex?", 5.1 answers "where to start?". "Often" means at least
  5 commits in the 180 days before the audited commit, merges excluded (set in
  FEAT-063 from portfolio data: 90 days miss Triton's main hotspot, 365 days reach
  the first version of most projects, and 4 or 6 commits give the same scores as 5).
- **The rule applies to future criteria** that share their evidence: 12.1 (with
  4.2), 14.2 (with 7.2, for the shared part) and 15.2 (with 5.2).

### Version

These changes form **Quality Framework v1.1**, a MINOR version: same scale, same
taxonomy, adjusted thresholds (`system-design.md` section 9). Scores computed with
the former rules keep the v1.0 label.

A new version creates new criterion rows, and a finding's fingerprint includes its
criterion id, so human verdicts would be lost. FEAT-066 therefore comes before any
rule change: a criterion points to its first version (`origin_id`), and fingerprints
and improvement task keys use that stable id. Criteria are matched by category and
name, so renaming one starts a new identity. The v1.1 record is created with the
first new rule (FEAT-067): no score computed with the former rules gets that label. Category weights are reviewed
separately (DOCS-023); that review decides its own version bump.

## Consequences

- Scores move although no repository changed. A step between v1.0 and v1.1 on a
  trend is a change of rules, not a change of quality.
- Each fixed item raises 2.3, 4.2, 4.3 and 4.5 (2.3: in the tool result that sets the score). In 4.1 and 4.4, a package counts until its
  last fixable vulnerability is gone.
- Dismissing a hadolint finding as a false positive now has its full effect: 7.3
  used to keep counting it.
- File-level churn is an approximation: a stable function in a file that changes
  often is still flagged by 5.1, and a renamed file starts again from zero.
- The churn threshold is fixed, so it weighs more on very active repositories.
- `composer audit` does not say whether a fix exists: the runner reports every PHP
  advisory as fixable, so the 4.1 exemption never applies to PHP.
- Several packages often come from one base image, so `n` in 4.4 can overstate the work.

## Results on the portfolio (2026-12-29)

The ten repositories were audited and scored again once every rule was in place
(CHORE-024). Scores are out of 100. The middle column applies v1.1 to the previous
audit, with the churn measured on 2026-12-29: it isolates the effect of the rules
from what changed in the repositories and in their analysis since that audit.

| Repository | v1.0, previous audit | v1.1, previous audit | v1.1, new audit |
|---|---|---|---|
| CC-Beacon | 71.7 | 73.8 | 77.3 |
| Engineering-Radar | 94.2 | 93.4 | 92.2 |
| GeoChallenge-Tracker | 92.7 | 92.5 | 92.7 |
| HexaRot | 89.7 | 91.2 | 91.2 |
| HiveMind | 73.9 | 72.3 | 72.3 |
| JobFlow | 73.8 | 72.7 | 73.3 |
| Stamped | 70.3 | 70.6 | 71.8 |
| Summit-Stats | 77.5 | 75.6 | 76.5 |
| Trello-Board-Init | 43.7 | 49.6 | 50.2 |
| Triton | 74.0 | 71.5 | 72.3 |

Engineering-Radar loses 1.2 points between the last two columns: two of its own
functions went above a complexity of 10.

## Alternatives considered

- **Keep both criteria of a pair at half weight each**: the defect would still
  lower two categories.
- **Apply the formula to every criterion**: the others already score a count, a
  proportion or a presence, so the number of items has its effect.
- **Relative churn threshold (the 20% most changed files) for 5.1**: a quiet
  repository always has some, so files with one or two commits would be flagged.
- **Score on the number of findings alone**: many LOW findings could then score
  below a single HIGH one.
- **Count every CVE in 4.1 and 4.4**: 160 findings on Engineering-Radar's images
  come down to 3 package updates, so the count would not reflect the work.
