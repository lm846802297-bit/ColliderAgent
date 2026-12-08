# Task brief: ColliderAgent central CI migration

- **Task ID:** 20261209-collider-central-ci
- **Prepared:** 2026-12-09
- **Repository:** `lm846802297-bit/ColliderAgent`
- **Baseline:** main `1254037e968d996befb2b69a40b019a6df0617de`
- **Prepared implementation:** branch `ci/central-ci-collideragent-20261209` at `9b32e871cc015309dc4354db3cb85aba80d946da`

## 1. Question and scope

Can central CI independently perform the repository's existing RCRPS and standards-adoption validations without losing PR and main coverage? Implement a trusted dispatcher first, enable and verify the manifest next, and retire duplicate local runs only after exact-head and integrated-main success. Fork, historical head, differing PR merge-tree and manual fallbacks remain available.

No MadGraph, Pythia8, Delphes, Magnus, production scan, detector simulation, or physics calculation is moved to or run on central CI. No scientific result is promoted by this task.

## 2. Sources and inputs

The inputs are the two existing validation workflows, their source scripts and schema tests at the baseline, the prepared implementation branch, the repository's `AGENTS.md`, and the central standards pinned in `research/standards-lock.yaml`. Primary physics sources and external datasets are not needed for this infrastructure task.

## 3. Baseline and standards

- Locked central standards: `14155487afc075d301fa7f6cf452c7bff137e869`.
- Applied profiles: `task-handoff`, `research-quality-gate`, `git-review-and-merge`, and `rcrps-v1.0.1`.
- Local extensions: `RESEARCH_COMPUTE_POLICY.md` and `docs/STRUCTURED_RESULT_DATA_STANDARD_v1.0.1.md`.
- The companion task-provenance record binds the actual brief and lock bytes by SHA-256.

## 4. Conventions

PR source identity means the full head SHA, distinct from the synthetic merge SHA. Forks are identified from the event head repository. A manifest must be read at the exact source head. Physics units and collider conventions are not applicable.

## 5. Assumptions and limitations

GitHub's trusted `workflow_run` bridge executes from the default branch, so it must be merged before the manifest PR can be automatically checked. Fork PRs cannot use repository secrets and require local fallback validation. Local simulations of fork events do not prove an actual hosted fork run occurred.

## 6. Known baseline

The existing local workflows run RCRPS schema and source-control compatibility tests, and validate standards lock, task provenance, reports, and applicable run manifests. Historical research results and archived artifacts remain unchanged.

## 7. Independent derivation

Not applicable: this is a software/validation workflow task. Review the source, event triggers, credential boundaries, source SHA and resulting CI evidence independently of the implementation pass.

## 8. Predeclared acceptance

1. Bridge bootstrap keeps both existing local validation workflows active and safely skips heads without a central manifest.
2. Python 3.12 central validation preserves the existing RCRPS and standards checks, and validates applicable structured result records; record zero matching records explicitly rather than implying data were checked.
3. The actual manifest PR head and its integrated main commit both pass central CI and receive exact-SHA status callbacks before local regular checks are retired.
4. Forks, older heads, differing PR merge trees and manual requests retain applicable local validation. Tests exercise routing and error handling; hosted and simulated cases are reported separately.
5. No HEP simulation or change to unrelated research branches and records occurs.

## 9. Outputs

Focused bootstrap, manifest, and fallback PRs; workflow adapter tests; this brief and task provenance; exact PR-head and main CI evidence; and an updated central migration register. Numerical results, event samples, and physical derivations are not applicable.

## 10. Open questions

Whether a hosted fork PR and real archived RCRPS records are available must be checked and reported. The absence of matching archived records means validator behavior can be tested with fixtures but cannot be described as validation of real result data.
