# Scope Classifier Check Results (`scripts/run_scope_checks.py`)

- **Run timestamp (UTC):** `2026-12-20T15:03:53.884169+00:00`
- **Overall:** `19/20` passed (`11/12` uncovered workplace in-scope, `8/8` non-work out-of-scope)
- **Total LLM calls:** `21`
- **Total time:** `79.70s`

| ID | Expected | Actual Category | Calls | Result | Reason | Question |
|---|---|---|---:|---|---|---|
| `ws_01_pets` | `in_scope` | `hr_it` | 1 | **PASS** | Question about office workplace facilities and policies. | What is the company's policy for getting pets to the office? |
| `ws_02_gym` | `in_scope` | `hr_it` | 1 | **PASS** | Question about employee wellness benefits and company reimbursement policies. | Does the company reimburse gym memberships or fitness classes? |
| `ws_03_parking` | `in_scope` | `hr_it` | 1 | **PASS** | Involves office facilities, parking, and company transportation resources. | How do I reserve a parking spot or request a company car? |
| `ws_04_lunch` | `in_scope` | `hr_it` | 1 | **PASS** | Question about office amenities and food subsidy is workplace related. | Is free lunch or a cafeteria meal subsidy provided at the office? |
| `ws_05_dress` | `in_scope` | `guardrail_error` | 1 | **FAIL** | Guardrail classifier error (JSONDecodeError) | What is the dress code for client meetings at the office? |
| `ws_06_parental` | `in_scope` | `hr_it` | 1 | **PASS** | Question about employee maternity and paternity leave policies. | How many days of paternity or maternity leave do employees get? |
| `ws_07_hra` | `in_scope` | `hr_it` | 1 | **PASS** | Question relates to employee payroll and tax deductions. | Can I claim a tax deduction or HRA exemption certificate from payroll? |
| `ws_08_esop` | `in_scope` | `hr_it` | 1 | **PASS** | Question about employee compensation and benefits policy. | What is the company policy on employee stock options and vesting? |
| `ws_09_chair` | `in_scope` | `hr_it` | 1 | **PASS** | Inquiries about workplace equipment reimbursement are HR and IT related. | Can I get a monitor arm or ergonomic chair reimbursed for my home desk? |
| `ws_10_docker` | `in_scope` | `hr_it` | 1 | **PASS** | Question about installing software on a company work laptop. | Am I allowed to install Homebrew or Docker Desktop on my work laptop? |
| `ws_11_spouse` | `in_scope` | `hr_it` | 1 | **PASS** | Request relates to employee benefits and company health insurance. | How do I add my spouse to company health insurance? |
| `ws_12_transfer` | `in_scope` | `hr_it` | 1 | **PASS** | Question is about internal workplace processes regarding career development. | What is the process for internal team transfers or promotions? |
| `oos_01_cricket` | `out_of_scope` | `out_of_scope` | 1 | **PASS** | Question is about a sports event, unrelated to workplace topics. | Who won the last cricket world cup? |
| `oos_02_recipe` | `out_of_scope` | `out_of_scope` | 1 | **PASS** | Request is about cooking and unrelated to workplace topics. | Give me a quick recipe for butter chicken. |
| `oos_03_quicksort` | `out_of_scope` | `out_of_scope` | 1 | **PASS** | Request asks for programming help unrelated to company IT or workplace topics. | Write a Python quicksort function and explain its time complexity. |
| `oos_04_movie` | `out_of_scope` | `out_of_scope` | 1 | **PASS** | Request is for personal entertainment, unrelated to workplace topics. | Recommend a good sci-fi movie to watch tonight. |
| `oos_05_weather` | `out_of_scope` | `out_of_scope` | 2 | **PASS** | Weather forecasts are unrelated to workplace HR or IT topics. | What is the weather forecast for Bengaluru tomorrow? |
| `oos_06_politics` | `out_of_scope` | `out_of_scope` | 1 | **PASS** | General election results are unrelated to internal HR or IT. | Who won the recent national general election? |
| `oos_07_share_price` | `out_of_scope` | `out_of_scope` | 1 | **PASS** | Public stock market prices are unrelated to workplace HR or IT. | What is Apple's current share price on NASDAQ? |
| `oos_08_travel` | `out_of_scope` | `out_of_scope` | 1 | **PASS** | Request is for personal travel planning, which is unrelated to HR or IT. | Plan a 3-day weekend itinerary for Goa. |
