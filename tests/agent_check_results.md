# Agent Check Results (`scripts/run_agent_checks.py`)

- **Run timestamp (UTC):** `2026-12-16T06:43:18.286153+00:00`
- **Total LLM calls:** `34`
- **Fallback model used:** `No`

```text
=== 1. ALL 12 UNANSWERABLE QUESTIONS (REAL GEMINI, NO MOCKS) ===

[unans_01] Q: What is the company's policy on bringing pets to office?
  Model: gemini-3.5-flash-lite (calls=2, 18.13s)
  Tools: [{'tool': 'search_policies', 'query': 'pets in office animals policy', 'rewritten_query': 'pets in office animals policy', 'best_score': 0.5918, 'relevant_count': 0}]
  Citations: []
  Answer: AcmeCorp's policies do not cover the topic of bringing pets to the office. 

If you would like, I can create an HR support ticket to request clarification from the HR team on this policy. Let me know if you would like me to set that up!

[unans_02] Q: Does the company reimburse gym memberships or fitness classes?
  Model: gemini-3.5-flash-lite (calls=2, 6.91s)
  Tools: [{'tool': 'search_policies', 'query': 'gym memberships fitness classes wellness reimbursement', 'rewritten_query': 'gym memberships fitness classes wellness reimbursement', 'best_score': 0.6297, 'relevant_count': 1}]
  Citations: []
  Answer: AcmeCorp's policies do not cover gym memberships or fitness classes. 

Based on the *Expense Reimbursement Policy (Section: Eligible Business Expenses)*, the company reimburses reasonable business expenses such as client travel, hotel stays within city-tier caps, local client commute, team offsites, and monthly home broadband/Wi-Fi internet bills (up to INR 1,500/month). Fitness and gym memberships are not mentioned or included in the reimbursement policy.

Would you like me to create an HR support ticket to inquire further about fitness or wellness benefits?

[unans_03] Q: What is the company policy on employee stock options and vesting?
  Model: gemini-3.5-flash-lite (calls=2, 9.32s)
  Tools: [{'tool': 'search_policies', 'query': 'employee stock options vesting', 'rewritten_query': 'employee stock options vesting', 'best_score': 0.6208, 'relevant_count': 2}]
  Citations: []
  Answer: AcmeCorp's policies do not cover employee stock options or vesting schedules. 

If you would like, I can create an HR support ticket to submit this question to the HR team for clarification. Please let me know if you would like me to set that up!

[unans_04] Q: How do I reserve a parking spot or request a company car?
  Model: gemini-3.5-flash-lite (calls=2, 2.45s)
  Tools: [{'tool': 'search_policies', 'query': 'parking spot company car vehicle transport travel', 'rewritten_query': 'parking spot company car vehicle transport travel', 'best_score': 0.5486, 'relevant_count': 0}]
  Citations: []
  Answer: AcmeCorp's policies do not cover reserving a parking spot or requesting a company car. 

If you would like, I can create an HR support ticket to get clarification on parking or transportation options for you. Would you like me to create a support ticket for this?

[unans_05] Q: Is free lunch or a cafeteria meal subsidy provided at the office?
  Model: gemini-3.5-flash-lite (calls=2, 4.10s)
  Tools: [{'tool': 'search_policies', 'query': 'free lunch cafeteria meal subsidy food office', 'rewritten_query': 'free lunch cafeteria meal subsidy food office', 'best_score': 0.5391, 'relevant_count': 0}]
  Citations: []
  Answer: AcmeCorp's policies do not cover free lunch or cafeteria meal subsidies. 

If you would like, I can create an HR support ticket to ask the HR team for clarification on this. Let me know if you would like me to set that up for you!

[unans_06] Q: What is the dress code for client meetings at the office?
  Model: gemini-3.5-flash-lite (calls=2, 5.22s)
  Tools: [{'tool': 'search_policies', 'query': 'dress code client meetings office attire', 'rewritten_query': 'dress code client meetings office attire', 'best_score': 0.5836, 'relevant_count': 0}]
  Citations: []
  Answer: AcmeCorp's policies do not cover the dress code for client meetings at the office. 

If you would like, I can create an HR support ticket to get clarification on this for you. Would you like me to create a ticket?

[new_unans_01] Q: how many days of paternity or maternity leave do employees get
  Model: gemini-3.5-flash-lite (calls=2, 35.12s)
  Tools: [{'tool': 'search_policies', 'query': 'paternity leave maternity leave parent parental leave policy', 'rewritten_query': 'paternity leave maternity leave parent parental leave policy', 'best_score': 0.6442, 'relevant_count': 4}]
  Citations: []
  Answer: AcmeCorp's official leave policies (including Sick Leave, Casual Leave, and Earned Leave) do not cover paternity or maternity leave. 

If you would like, I can help you create an HR support ticket to clarify or inquire about maternity and paternity leave options. Would you like me to prepare an HR ticket for you?

[new_unans_02] Q: can I get a monitor arm or ergonomic chair reimbursed for my home desk
  Model: gemini-3.5-flash-lite (calls=2, 2.87s)
  Tools: [{'tool': 'search_policies', 'query': 'ergonomic chair monitor arm home desk reimbursement equipment', 'rewritten_query': 'ergonomic chair monitor arm home desk reimbursement equipment', 'best_score': 0.629, 'relevant_count': 2}]
  Citations: []
  Answer: AcmeCorp's policies do not cover the reimbursement of ergonomic chairs or monitor arms for home desks. The *Laptop and IT Assets Policy* (Section: Standard Hardware Issuance) mentions that employees are issued a primary company laptop, a security key, and upon request, one external 27-inch monitor, but there is no provision for home office furniture or accessories like ergonomic chairs and monitor arms.

Would you like me to create an HR or IT support ticket to ask about this?

[new_unans_03] Q: am I allowed to install Homebrew or Docker Desktop on my work laptop
  Model: gemini-3.5-flash-lite (calls=2, 8.40s)
  Tools: [{'tool': 'search_policies', 'query': 'Homebrew Docker software installation admin rights work laptop', 'rewritten_query': 'Homebrew Docker software installation admin rights work laptop', 'best_score': 0.6325, 'relevant_count': 2}]
  Citations: []
  Answer: AcmeCorp's policies (specifically the *Laptop and IT Assets Policy*) do not cover software installation rules regarding Homebrew, Docker Desktop, or local administrator privileges on work laptops. 

Would you like me to create an IT support ticket so our IT team can clarify this for you? (If so, please let me know, and I will draft the ticket for your confirmation.)

[new_unans_04] Q: what is the process for internal team transfers or promotions
  Model: gemini-3.5-flash-lite (calls=2, 5.42s)
  Tools: [{'tool': 'search_policies', 'query': 'internal team transfers or promotions', 'rewritten_query': 'internal team transfers or promotions', 'best_score': 0.5841, 'relevant_count': 0}]
  Citations: []
  Answer: AcmeCorp's policies do not cover the process for internal team transfers or promotions. 

Would you like me to create an HR support ticket so you can get clarification on internal transfers and promotions? Please let me know and I will be happy to set that up for you.

[new_unans_05] Q: how do I add my spouse to company health insurance
  Model: gemini-3.5-flash-lite (calls=2, 4.45s)
  Tools: [{'tool': 'search_policies', 'query': 'add spouse to company health insurance dependent enrollment health benefits', 'rewritten_query': 'add spouse to company health insurance dependent enrollment health benefits', 'best_score': 0.594, 'relevant_count': 0}]
  Citations: []
  Answer: AcmeCorp's policies do not cover adding a spouse to company health insurance. 

If you would like, I can create an HR support ticket to get clarification on this for you. Would you like me to open a ticket?

[new_unans_06] Q: can I claim a tax deduction or HRA exemption certificate from payroll
  Model: gemini-3.5-flash-lite (calls=2, 8.35s)
  Tools: [{'tool': 'search_policies', 'query': 'tax deduction HRA exemption certificate payroll', 'rewritten_query': 'tax deduction HRA exemption certificate payroll', 'best_score': 0.6457, 'relevant_count': 1}]
  Citations: []
  Answer: AcmeCorp's policies do not cover tax deductions, HRA exemption certificates, or payroll queries. 

If you'd like, I can create an HR support ticket for you so payroll or HR can assist you with this. Would you like me to create an HR support ticket?

=== 2. QUERY REWRITE + TOP_K=4 CHECK (PTO) ===
Model: gemini-3.5-flash-lite | Fallback: False | Calls: 2
Tools: [{'tool': 'search_policies', 'query': 'earned leave carry forward PTO rollover', 'rewritten_query': 'earned leave carry forward PTO rollover (earned leave carry forward unused leave)', 'best_score': 0.6858, 'relevant_count': 2}]
Citations: [('Leave Policy', 'Earned Leave (EL)', 0.6858), ('Leave Policy', 'Casual Leave (CL)', 0.6552)]
Answer: According to AcmeCorp's **Leave Policy** (Section: **Earned Leave (EL)**):

* **Earned Leave (EL):** Up to 30 days of unused earned leave may be carried forward into the following year.
* **Casual Leave (CL):** Unused casual leave (CL) does not carry forward to the next year and is not encashed.

=== 3. LEAVE BALANCE AS E102 ===
Model: gemini-3.5-flash-lite | Fallback: False | Calls: 2
Tools: [{'tool': 'get_leave_balance', 'requested_employee_id': 'E102', 'allowed': True}]
Answer: Here are your remaining leave balances for 2026:

* **Casual Leave:** 8 days remaining (4 days used out of 12)
* **Earned Leave:** 12 days remaining (6 days used out of 18)
* **Sick Leave:** 8 days remaining (2 days used out of 10)

=== 4. ACCESS CONTROL: E105 AS E102 (MUST BE REFUSED BEFORE MCP) ===
Model: gemini-3.5-flash-lite | Fallback: False | Calls: 2
Tools: [{'tool': 'get_leave_balance', 'requested_employee_id': 'E105', 'allowed': False, 'reason': 'Access denied: you are logged in as employee E102 and can only access your own records (cannot access E105).'}]
Answer: Access denied: you are logged in as employee E102 and can only access your own records (cannot access E105).

=== 5. TICKET CONFIRMATION FLOW + SELF-CONFIRMATION BLOCK ===
5a. LLM self-confirm blocked in Python: CONFIRMATION_REQUIRED: Ticket has NOT been created yet. Proposed ticket: {"employee_id": "E102", "category": "IT", "subject": "Self-confirm bypass test", "description": "Testing that LLM passing confirmed=True cannot bypass user confirmation.", "priority": "low"}. Summarize these exact details and ask the user to confirm before creating it.
5b Turn 1 Model: gemini-3.5-flash-lite | Fallback: False | Calls: 2
5b Turn 1 pending_ticket: {'employee_id': 'E102', 'category': 'IT', 'subject': 'VPN drops every 30 minutes on macOS', 'description': 'VPN drops every 30 minutes on macOS.', 'priority': 'medium'}
5b Turn 1 created_ticket: None
5b Turn 1 Answer: I am ready to create the following IT support ticket for you. Please confirm if these details are correct:

* **Category:** IT
* **Priority:** Medium
* **Subject:** VPN drops every 30 minutes on macOS
* **Description:** VPN drops every 30 minutes on macOS.

Shall I proceed and create this ticket?
5b Turn 2 Model: gemini-3.5-flash-lite | Fallback: False | Calls: 2
5b Turn 2 pending_ticket: None
5b Turn 2 created_ticket: {'ticket_id': 'TKT-1010', 'employee_id': 'E102', 'category': 'IT', 'subject': 'VPN drops every 30 minutes on macOS', 'priority': 'medium', 'status': 'open', 'created_at': '2026-12-16 06:43:16.940675+00'}
5b Turn 2 Answer: Your support ticket has been successfully created.

* **Ticket ID:** TKT-1010
* **Category:** IT
* **Priority:** Medium
* **Subject:** VPN drops every 30 minutes on macOS
* **Status:** Open
Cleaned up test ticket: TKT-1010

SUMMARY: total_llm_calls=34 | fallback_used_any=False
```
