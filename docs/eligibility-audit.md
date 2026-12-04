# Claude for Open Source Eligibility Audit & Tracker

**Official Program:** https://claude.com/contact-sales/claude-for-oss  
**Official Terms:** https://www.anthropic.com/claude-for-oss-terms  
**Audited GitHub Account:** [`Osman0877`](https://github.com/Osman0877)  
**Audit Date:** 2026-12-04

---

## 1. Executive Summary

At the time of initial audit (`2026-12-04`), **`Osman0877` does NOT yet qualify** for Anthropic's Claude for Open Source program. While the GitHub account meets the 2-year minimum account age requirement, neither of the pre-existing repositories (`Guardian`, `SampleWebsite`) satisfies the licensing, external contributor, dependent, download, or criticality thresholds.

Launching **`toolcodec`** under an MIT license addresses the general OSI-license and recent-activity prerequisites immediately and creates a credible, contributor-friendly path toward the **Community Builder (20+ external contributors)**, **Maintainer (500+ dependent repos / 100+ dependent packages / 200k+ monthly downloads)**, or **Ecosystem Impact** routes.

---

## 2. General Eligibility Requirements (Section 2.3 of Official Terms)

| Requirement | Status | Evidence / Notes |
| --- | --- | --- |
| Natural person (not a corporation/entity) | **Needs User Verification** | Cannot be verified automatically from GitHub API. |
| At least 18 years old or age of majority | **Needs User Verification** | User must confirm legal age before applying. |
| Legal resident of Claude.ai-supported country & not export-restricted | **Needs User Verification** | User must confirm jurisdiction eligibility. |
| Not an Anthropic employee/contractor/agent or family member | **Needs User Verification** | User must confirm prior to application. |
| Existing GitHub account in good standing >= 2 years old | **Satisfied** | `Osman0877` created `2023-07-13T16:02:23Z` (~3.4 years old as of `2026-12-04`). |
| Public OSS activity within preceding 90 days | **Satisfied (and reinforced by `toolcodec`)** | `Guardian` pushed `2026-09-19`; `SampleWebsite` pushed `2026-11-22`; `toolcodec` active `2026-12-04`. |
| Maintain/contribute to >= 1 project under OSI-approved license | **Satisfied once `toolcodec` is published** | `Guardian` and `SampleWebsite` have `license: null`. `toolcodec` uses `MIT`. |

---

## 3. Existing Repositories Audit (`Osman0877`)

| Repository | Created | Last Push | License | Stars / Forks | Realistic Qualification Potential |
| --- | --- | --- | --- | --- | --- |
| `Osman0877/Guardian` | `2026-09-19` | `2026-09-19` | None (`null`) | 0 / 0 | **No** — personal C# app, no OSI license, no public package, 0 external contributors/dependents. |
| `Osman0877/SampleWebsite` | `2026-11-22` | `2026-11-22` | None (`null`) | 0 / 0 | **No** — skeleton repo containing only `.gitattributes` and `.gitignore`. |

---

## 4. Program Eligibility Tracks Assessment (Sections 2.1 & 2.2)

| Track | Official Threshold | Current Status | Assessment |
| --- | --- | --- | --- |
| **Maintainer — Dependents** | >= 500 dependent repos OR >= 100 dependent packages (GitHub dependency graph / registries) | **0** (Not satisfied) | Achievable long-term if `toolcodec` is published to PyPI and adopted in CI/agent repos. |
| **Maintainer — Downloads** | >= 200,000 combined monthly downloads across public registries | **0** (Not satisfied) | Requires sustained PyPI adoption after publishing releases. |
| **Maintainer — Foundation Committer** | Listed committer/maintainer on CPython, Rust, Node.js TSC, Apache PMC, CNCF, Kubernetes, Linux, Django, Rails, etc. | **No** (Not satisfied) | Not applicable unless elected to a foundation project. |
| **Maintainer — Active Contributor** | >= 100 merged PRs authored into public repos you do not own in last 12 months | **0** (Not satisfied) | Realistic parallel personal goal alongside maintaining `toolcodec`. |
| **Maintainer — Community Builder** | >= 20 unique external contributors with merged PRs in last 12 months on a repo you maintain | **0** (Not satisfied) | **Most realistic track for `toolcodec`** via modular provider adapters, lint rules, and `good first issue` onboarding. |
| **Maintainer — Critical Infrastructure** | OpenSSF criticality score >= 0.4 | **N/A / Not satisfied** | Tracked via OpenSSF / deps.dev once project gains history. |
| **Ecosystem Impact (Discretionary)** | Foundational transitive dependency or developer tooling the ecosystem meaningfully depends on | **Not satisfied** | Viable fallback if `toolcodec` becomes widely relied upon in MCP/agent CI pipelines. |

---

## 5. Live Metrics Dashboard (`toolcodec`)

Run `python scripts/update_oss_metrics.py --repo Osman0877/toolcodec --pypi toolcodec` to refresh real figures from GitHub REST API and PyPI.

| Metric | Observed Value | Target for Eligibility | Data Source |
| --- | --- | --- | --- |
| License | `MIT` | OSI-approved | `LICENSE` |
| Unique external contributors (last 12m, merged PRs) | 0 | 20+ | GitHub API (`pulls?state=closed`) |
| Merged external PRs (total) | 0 | — | GitHub API |
| GitHub stars / forks | 0 / 0 | Qualitative signal | GitHub API |
| Dependent repositories | Not exposed via REST API (check GitHub Insights -> Dependency graph) | 500+ | GitHub Dependency Graph |
| Dependent packages | 0 | 100+ | PyPI / Libraries.io / GitHub |
| Monthly PyPI downloads | Not yet published to PyPI | 200,000+ | PyPIStats API |
| OpenSSF criticality score | Not yet indexed | >= 0.4 | OpenSSF Criticality Score |
| Author's external merged PRs (last 12m) | 0 | 100+ | GitHub Search API |
