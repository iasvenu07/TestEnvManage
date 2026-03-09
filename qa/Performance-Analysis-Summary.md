# Performance Analysis Summary – Online E-Commerce Website

## 1. Objective
Assess responsiveness and stability of browse and checkout flows under baseline and moderate concurrent load.

## 2. Test Setup
- **Tools**: Lighthouse (front-end), k6/JMeter (API + user-flow load)
- **Environment**: Staging (prod-like, sandbox integrations)
- **Profiles**:
  - Baseline single-user journey
  - 50 virtual users browse mix
  - 100 virtual users with 20% checkout mix

## 3. Key KPIs and Observations
| KPI | Target | Observed | Status |
|---|---:|---:|---|
| Home page LCP | < 2.5s | 2.2s | Pass |
| Category page fully loaded | < 3.0s | 2.8s | Pass |
| PDP fully loaded | < 3.0s | 3.1s | Near miss |
| Checkout API p95 | < 800ms | 920ms | Fail |
| Error rate under 100 VUs | < 1% | 1.6% | Fail |

## 4. Bottlenecks Identified
1. Pricing/tax computation endpoint latency increases under checkout concurrency.
2. Payment callback processing queue exhibits delayed acknowledgement peaks.
3. Product detail image payloads are not consistently optimized for all resolutions.

## 5. Recommendations
- Add caching and query optimization for pricing/tax service.
- Introduce idempotent payment callback handler + queue worker autoscaling.
- Serve next-gen image formats with responsive sizing and lazy loading.
- Re-run load profile after fixes with step-up test (25 → 50 → 100 → 150 VUs).

## 6. Conclusion
Browsing performance is acceptable at baseline, but checkout and payment paths require optimization before production-scale launch.
