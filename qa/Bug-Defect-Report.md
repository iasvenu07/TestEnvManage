# Bug / Defect Report – Online E-Commerce Website

## Defect Summary
| Severity | Count |
|---|---:|
| Critical | 1 |
| High | 2 |
| Medium | 3 |
| Low | 2 |
| **Total** | **8** |

## Defect Details

### BUG-001 (Critical)
- **Title**: Payment success response does not update order status to `Paid`.
- **Module**: Payment Gateway / Order Service
- **Environment**: Staging, Chrome 122
- **Steps to Reproduce**:
  1. Add in-stock item to cart.
  2. Proceed to checkout and complete payment with valid test card.
  3. Open order details page.
- **Expected**: Order status should be `Paid` and confirmation email sent.
- **Actual**: Order stays `Pending Payment`; no email triggered.
- **Impact**: Revenue-risk and customer confusion; fulfillment blocked.

### BUG-002 (High)
- **Title**: Coupon discount applied twice when quantity updated after coupon application.
- **Module**: Cart Pricing Engine
- **Expected**: Coupon should apply once according to rule.
- **Actual**: Discount doubles after quantity edit + refresh.

### BUG-003 (High)
- **Title**: Broken footer link to Returns Policy (`/returns-policy`) returns 404.
- **Module**: Footer Navigation
- **Expected**: Valid policy page.
- **Actual**: 404 page.

### BUG-004 (Medium)
- **Title**: Search filter reset does not clear selected price range on mobile viewport.
- **Module**: Search/Filter UI

### BUG-005 (Medium)
- **Title**: Out-of-stock item can be added to cart from quick view modal.
- **Module**: PDP / Quick View

### BUG-006 (Medium)
- **Title**: Login error message lacks field-level hint for invalid email format.
- **Module**: Authentication UX

### BUG-007 (Low)
- **Title**: PDP image thumbnail focus state not visible via keyboard tab navigation.
- **Module**: Accessibility/UI

### BUG-008 (Low)
- **Title**: Minor alignment shift of cart icon badge at 125% browser zoom.
- **Module**: Header UI

## Defect Trend & Recommendation
- Highest risk area: payment-status synchronization and cart pricing.
- Fix order:
  1. BUG-001 (release blocker)
  2. BUG-002, BUG-003
  3. Remaining medium/low defects in subsequent patch.
