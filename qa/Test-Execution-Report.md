# Test Execution Report – Online E-Commerce Website

## 1. Execution Snapshot
- **Build**: Staging build `v1.0.0-rc2`
- **Cycle**: Regression + UAT support
- **Date Range**: 2026-03-08 to 2026-03-09
- **Executed By**: QA Team

## 2. Test Case Execution Status
| Metric | Value |
|---|---:|
| Total test cases planned | 36 |
| Executed | 36 |
| Passed | 28 |
| Failed | 8 |
| Blocked | 0 |
| Pass Rate | 77.8% |

## 3. Module-wise Results
| Module | Passed | Failed | Notes |
|---|---:|---:|---|
| Registration/Login | 4 | 1 | Minor validation UX issue |
| Search & Filter | 3 | 1 | Mobile reset behavior defect |
| Product Detail | 2 | 1 | OOS add-to-cart bug via quick view |
| Cart | 4 | 2 | Discount double-application defect |
| Checkout | 3 | 0 | Stable in normal load |
| Payment | 3 | 2 | Order status sync issue (critical) |
| Broken Links | 4 | 1 | Footer returns policy 404 |
| Usability | 3 | 0 | Task completion acceptable |
| Performance (baseline) | 2 | 0 | Needs follow-up load tuning |

## 4. Exit Criteria Assessment
- P1/P2 coverage: **Met** (100% executed)
- Critical open defects: **Not met** (BUG-001 open)
- Broken link threshold: **Not met** (known 404)
- Performance baseline: **Partially met**

## 5. Overall Recommendation
**Do not release** until Critical and High defects are resolved and re-tested. Run a focused re-regression on checkout, payment callbacks, and pricing calculations after fixes.
