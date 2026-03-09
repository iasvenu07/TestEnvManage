# Test Plan – Online E-Commerce Website

## 1. Objective
Validate that the e-commerce platform supports a reliable end-to-end purchase journey while maintaining functional correctness, usability, and acceptable performance.

## 2. Scope
### In Scope
- User registration and login
- Product search and filtering
- Product detail pages (PDP)
- Add-to-cart and cart updates
- Checkout workflow
- Payment gateway scenarios
- Order confirmation and notification behavior
- Broken link validation across key navigation surfaces
- Baseline performance behavior under load

### Out of Scope
- ERP/WMS back-office integration deep validation
- Native mobile app testing
- Third-party fraud engine model validation
- Security penetration testing (covered only at smoke level)

## 3. Test Types and Strategy
- **Functional testing**: happy-path + negative-path coverage for all critical flows.
- **Broken link testing**: crawler-assisted and manual validation of high-value pages.
- **Cart validation**: pricing/tax/discount accuracy checks and persistence checks.
- **Payment testing**: positive/negative authorization scenarios by payment method.
- **Usability testing**: task-based walkthroughs and heuristic review.
- **Performance testing**: baseline page speed and load profile around browse + checkout.

## 4. Test Environment
- **Environments**: QA/Staging with production-like catalog and payment sandbox.
- **Browsers**: Chrome, Firefox, Edge, Safari (latest stable).
- **Devices**: Desktop (Windows/macOS), mobile viewport (iOS/Android common sizes).
- **Test accounts**:
  - New user account
  - Existing user with order history
  - Guest checkout profile (if feature enabled)
- **Data setup**:
  - Products with/without discounts
  - In-stock and out-of-stock items
  - Multiple shipping zones / tax regions

## 5. Entry and Exit Criteria
### Entry Criteria
- Build deployed to QA/Staging
- Core services available (catalog, cart, checkout, payment sandbox, email stub)
- Test data prepared

### Exit Criteria
- 100% execution of P1/P2 test cases
- 0 open Critical/High defects for checkout/payment/login
- Broken link rate on key pages < 1%
- Performance KPIs within threshold (or approved exception)

## 6. Defect Severity Model
- **Critical**: Revenue loss / blocked checkout / payment failure with no workaround.
- **High**: Key feature failure with limited workaround.
- **Medium**: Functional inconsistency; non-blocking.
- **Low**: Minor UI/content issues.

## 7. Risks and Mitigation
- **Third-party payment sandbox instability** → retry window + controlled mock fallback.
- **Catalog volatility** → fixed regression product set.
- **Environment drift** → daily smoke + config snapshot.

## 8. Deliverables
- Test Plan
- Test Scenarios & Test Cases
- Bug/Defect Report
- Test Execution Report
- Performance Analysis Summary
