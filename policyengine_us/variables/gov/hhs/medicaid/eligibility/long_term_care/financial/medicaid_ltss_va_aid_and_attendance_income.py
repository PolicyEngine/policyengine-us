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
        "416.1103(a)(7), Ohio Admin. Code 5160:1-6-03.1(H)(1)(a), OAR "
        "461-145-0580, and Ala. Admin. Code r. 560-X-25-.10(3), VA Aid and "
        "Attendance payments are excluded from countable income for "
        "institutional Medicaid LTSS eligibility. Any portion also deposited "
        "into a qualified income trust must be reported in "
        "medicaid_ltss_exempt_unearned_income_deposited_to_qit so it is not "
        "deducted twice."
    )
    reference = (
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.1",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0580",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.10",
    )
