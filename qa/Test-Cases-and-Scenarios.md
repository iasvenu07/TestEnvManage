# Test Scenarios and Test Cases – Online E-Commerce Website

## Legend
- **Priority**: P1 (critical), P2 (major), P3 (nice-to-have)
- **Type**: F (Functional), BL (Broken Link), C (Cart), PG (Payment), U (Usability), P (Performance)

## A. Functional Test Scenarios

| ID | Type | Priority | Scenario | Preconditions | Steps | Expected Result |
|---|---|---|---|---|---|---|
| TC-001 | F | P1 | User registration with valid data | User not registered | Open Register → enter valid data → submit | Account created; verification message shown/sent |
| TC-002 | F | P1 | Registration with duplicate email | Existing user email present | Register using existing email | Error shown: email already in use |
| TC-003 | F | P1 | Login with valid credentials | Existing active account | Login with correct username/password | User lands on account/home; session active |
| TC-004 | F | P1 | Login with invalid password | Existing account | Login with wrong password | Clear error shown; no session created |
| TC-005 | F | P1 | Search by keyword | Catalog contains searchable item | Search exact/partial product name | Relevant products listed |
| TC-006 | F | P2 | Filter by category and price | Multiple products in category | Apply category + price filters | Results match filter criteria |
| TC-007 | F | P2 | PDP content validation | Product exists | Open PDP | Name, images, price, stock, description visible |
| TC-008 | F | P1 | Add product to cart from PDP | Product in stock | Click Add to Cart | Item appears in cart with correct qty=1 |
| TC-009 | F | P1 | Update cart quantity | Item in cart | Change qty from 1→3 | Subtotal updates correctly |
| TC-010 | F | P2 | Remove item from cart | Item in cart | Remove item | Item removed; totals recalculated |
| TC-011 | F | P1 | Checkout with valid address/shipping | Cart has eligible items | Proceed checkout → fill details → continue | Moves to payment successfully |
| TC-012 | F | P1 | Order confirmation after payment | Successful payment | Complete payment | Confirmation page with order ID + summary |
| TC-013 | F | P2 | Order notification email | Completed order | Wait/check mailbox or email stub | Confirmation email delivered with correct details |

## B. Broken Link Test Scenarios

| ID | Type | Priority | Scenario | Steps | Expected Result |
|---|---|---|---|---|---|
| TC-014 | BL | P1 | Header navigation links | Click each header link from home and category pages | HTTP 200; correct destination |
| TC-015 | BL | P1 | Category and sub-category links | Traverse all category menu entries | No 404/500; expected category page |
| TC-016 | BL | P1 | Product links from listing | Open first N products from each category | PDP opens successfully |
| TC-017 | BL | P2 | Footer links (policy/contact/help) | Click all footer links | Correct page and content displayed |
| TC-018 | BL | P2 | External links | Open external links in new tab | Link resolves; no malformed redirect loop |

## C. Shopping Cart Validation

| ID | Type | Priority | Scenario | Steps | Expected Result |
|---|---|---|---|---|---|
| TC-019 | C | P1 | Multiple item add | Add 3 different items | All items present with correct pricing |
| TC-020 | C | P1 | Quantity boundary values | Set qty to min, max, and invalid values | Valid boundaries accepted; invalid blocked with message |
| TC-021 | C | P1 | Discount application | Apply valid coupon | Discount applied correctly and reflected in total |
| TC-022 | C | P1 | Tax and shipping calculation | Set destination and shipping mode | Tax/shipping computed per rules |
| TC-023 | C | P2 | Cart persistence post-login | Add as guest → login | Cart retained/merged as per business rule |
| TC-024 | C | P2 | Cart persistence across sessions | Add item, logout/close browser, re-open | Cart restored for logged-in user |

## D. Payment Gateway Test Scenarios

| ID | Type | Priority | Scenario | Steps | Expected Result |
|---|---|---|---|---|---|
| TC-025 | PG | P1 | Credit/debit card success | Pay with valid test card | Payment success; order placed |
| TC-026 | PG | P1 | Credit/debit card failure | Use declined test card | Clear failure reason; user can retry |
| TC-027 | PG | P1 | Wallet success | Pay with wallet sandbox account | Payment success; order status updated |
| TC-028 | PG | P1 | UPI/Net banking success | Complete UPI/NetBanking flow | Payment captured; order confirmed |
| TC-029 | PG | P1 | User aborts payment | Cancel on gateway page | Order remains unpaid/pending as defined |
| TC-030 | PG | P1 | Timeout handling | Simulate gateway timeout | Retry/message shown; no duplicate order |

## E. Usability Scenarios

| ID | Type | Priority | Scenario | Steps | Expected Result |
|---|---|---|---|---|---|
| TC-031 | U | P2 | Find and purchase in under 5 min | New user attempts buy task | User completes purchase with minimal confusion |
| TC-032 | U | P2 | Content clarity on PDP | Review product specs and CTA | Information understandable; CTA obvious |
| TC-033 | U | P3 | Error message quality | Trigger form and payment errors | Messages actionable and non-technical |

## F. Performance Scenarios

| ID | Type | Priority | Scenario | Steps | Expected Result |
|---|---|---|---|---|---|
| TC-034 | P | P1 | Home/category/PDP load time | Measure via Lighthouse/WebPageTest | Meets baseline thresholds |
| TC-035 | P | P1 | Concurrent browse load | Run 50/100 virtual users | Acceptable response times and error rate |
| TC-036 | P | P1 | Checkout under load | Run concurrent checkout attempts | No major latency spike or transaction loss |
