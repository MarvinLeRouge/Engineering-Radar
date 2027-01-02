# 0017. Category weights follow the number of criteria below three

**Status:** Accepted
**Date:** 2027-01-02
**Deciders:** Jean Ceugniet
**Sources:** DOCS-023, [Quality Framework](../quality-framework.md) 3.1, category scores of the ten portfolio repositories on 2027-01-02

## Context

The category weights were set in August 2026 for 15 categories: 10 for Security, 10
for Testing, about 6.15 for each of the others. Only 8 categories are scored today, and
category 12 comes next (FEAT-071). Two questions follow.

**Security loses share with each new category.** Its share of the global score is
17.6% with 8 categories, 15.9% with category 12, 12.3% with 11, 12, 13 and 15, and the
10% first decided with all 15.

**A criterion weighs more in a small category.** A category's weight is split between
its criteria. Once category 12 is scored, with its two criteria, a repository with no
environment separation (12.2 at 0) would lose 4.9 points out of 100, against 1.4 for a
dependency with a HIGH vulnerability (4.1).

## Decision

1. **Security and Testing keep their weight (10).** What was decided is that they count
   about 1.6 times as much as an ordinary category, and that does not change. The 17.6%
   was never chosen: it only comes from the categories still missing.
2. **Below three criteria, a category's weight is proportional to their number.** Three
   or more give the full weight, two give two thirds, one gives a third.
   - A criterion that only refers to another one (7.3, 8.2, 12.1, 15.2) is not counted.
   - 14.2 is counted: it only shares part of its evidence with 7.2.
   - The count is the one of the framework, not of what is already implemented or
     applicable to a repository. Weights therefore stay fixed within a version.
3. **A weight change is a MINOR version as long as no global score of the portfolio
   moves by more than 2 points out of 100 at equal measurements.** Beyond that, it is
   MAJOR. `system-design.md` section 9 mentioned a tolerance without giving it a value.
   The 2 points are a choice, not a measurement.
4. **The new weights form v1.2, created by FEAT-071** together with category 12: one
   step on the trends and one new audit of the portfolio instead of two. v1.1 and its
   weights stay in force until then.

| Category | Criteria counted | Weight in v1.1 | Weight in v1.2 |
|---|---|---|---|
| Testing (3), Security (4) | 3 or more | 10 | 10 |
| Documentation (8), API / UX (10), Configuration (12), Technical debt (15) | 2 | 6.15 | 4.1 |
| Performance (6) | 1 | 6.15 | 2.05 |
| The eight others | 3 or more | 6.15 | 6.15 |

The weights no longer add up to 100. The global score divides by the sum of the weights
of the scored categories, so only their proportions matter.

## Consequences

- With category 12 scored, 12.2 at 0 costs 3.5 points instead of 4.9. One of its criteria
  still weighs about 1.4 times a Security criterion, against 2.2 with the former weights.
- Among the categories scored today, only Documentation changes. At equal measurements,
  and before category 12 is added, scores out of 100 move by at most 1.1 point:

| Repository | v1.1 weights | v1.2 weights |
|---|---|---|
| CC-Beacon | 77.3 | 77.0 |
| Engineering-Radar | 97.2 | 97.1 |
| GeoChallenge-Tracker | 92.7 | 92.4 |
| HexaRot | 91.2 | 90.8 |
| HiveMind | 77.9 | 77.1 |
| JobFlow | 73.3 | 73.4 |
| Stamped | 71.8 | 70.8 |
| Summit-Stats | 76.5 | 76.8 |
| Trello-Board-Init | 85.5 | 85.0 |
| Triton | 72.3 | 71.8 |

- A category with only some of its criteria implemented already has its full weight, so
  a new category is best delivered complete.
- Adding a criterion to a category that has one or two changes its weight, so it needs a
  new version.

## Alternatives considered

- **Keep Security and Testing at 17.6% each**: with 12 categories their weight would
  go from 10 to 16.7, 2.7 times an ordinary category, and would have to be computed again
  for each new category.
- **Keep the same weight for small categories**: the weight would reflect the subject
  only, but a missing template file would cost more than three times a HIGH vulnerability.
- **Half weight for categories 12 and 15 only**: closer to the weight of a Security
  criterion, but an exception for two categories, with no rule for the next ones.
- **Apply the weights at once, in a separate task**: their effect would show alone on the
  trends, at the cost of scoring the portfolio twice. The table above gives that effect.
