from policyengine_us.model_api import *


class medicaid_ltss_va_aid_and_attendance_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS excluded VA Aid and Attendance allowance"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly Veterans Affairs Aid and Attendance or Housebound allowance "
        "included within gross monthly unearned income (either via "
        "medicaid_ltss_reported_gross_unearned_income or via the annual "
        "veterans_benefits fallback in ssi_unearned_income). Under 20 CFR "
        "416.1103(b)(1), Ohio Admin. Code 5160:1-6-03.1(H)(1)(a), OAR "
        "461-145-0580, Ala. Admin. Code r. 560-X-25-.10(3), GA DHS Medicaid "
        "Policy Manual § 2499 (covering both VA Aid and Attendance and VA "
        "Housebound Allowance), 405 IAC 2-1.1-5(g) and Indiana Medicaid PM "
        "2840.10.10 (covering both VA Aid and Attendance and VA Housebound "
        "Allowance), IDAPA 16.03.05.720.04.c (Idaho), A.A.C. R9-28-408(B) "
        "(Arizona), Tenn. Comp. R. & Regs. 1200-13-20-.06(3)(b)61.(i) "
        "(Tennessee, covering VA Aid and Attendance and Housebound "
        "Allowances; VA unusual medical expenses and reduced $90 pensions "
        "are unmodeled), N.M. Admin. Code § 8.281.500.19(B)(4) (New "
        "Mexico; VA unusual medical expenses are unmodeled), Oklahoma "
        "(OAC 317:35-5-41.6(a)(6)(B)), Kentucky (907 KAR 20:035 and 20 CFR "
        "416.1103(a)(7), covering VA Aid and Attendance, Housebound, and "
        "unusual medical expense reimbursements), and Arkansas (AR DHS MS "
        "H-111 #2, covering VA Aid and Attendance, Housebound, and "
        "continuing/unusual medical expense reimbursements CME/UME), these "
        "non-income VA allowances and medical-expense reimbursements are "
        "excluded from countable income for "
        "institutional Medicaid LTSS eligibility (in Hawaii, ordinary VA Aid "
        "and Attendance is countable under CMS-approved 209(b) State Plan "
        "Attachment 2.6-A Supplement 4 p. 122 while VA Housebound allowances "
        "are excluded via hi_medicaid_ltss_va_housebound_allowance_income). "
        "Any portion also "
        "deposited into a qualified income trust must be reported in "
        "medicaid_ltss_exempt_unearned_income_deposited_to_qit so it is not "
        "deducted twice."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.1",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0580",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.10",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2499/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1.1-5",
        "https://www.in.gov/dA/0080ff1385/Medicaid_PM_2800.pdf?language_id=1#page=32",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=47",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-408",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.06",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
