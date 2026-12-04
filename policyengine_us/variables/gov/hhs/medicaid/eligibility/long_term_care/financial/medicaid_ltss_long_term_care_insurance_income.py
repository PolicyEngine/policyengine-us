from policyengine_us.model_api import *


class medicaid_ltss_long_term_care_insurance_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS monthly long-term care insurance benefit receipts"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly long-term care insurance benefit payments included in the "
        "applicant's reported gross unearned income. Colorado excludes "
        "long-term care insurance benefits from eligibility income under "
        "10 CCR 2505-10 § 8.100.7.C.3 (counting them instead toward "
        "post-eligibility patient payment), and Arkansas excludes LTCI "
        "payments from the 300% income cap under MS H-112 (Code of AR Rules "
        "Part 1333, p. 265) without requiring a Miller Income Trust unless "
        "other countable income exceeds the cap. In Iowa, unrestricted or "
        "retained LTCI payments remain countable income under 20 CFR "
        "§ 416.1103(a)(5)(i)-(ii) and Iowa HHS Employees' Manual, Title 8, "
        "Chapter I (printed p. 23 / PDF p. 26) and Chapter E (printed pp. 30 "
        "and 44 / PDF pp. 35 and 49); report total LTCI receipts included in "
        "reported gross unearned income here and also report the qualifying "
        "medical/social-service reimbursement or restricted prospective "
        "payment portion in ia_medicaid_ltss_qualifying_ltci_reimbursements "
        "to exclude it from Iowa's 300% Special Income and 125% MAIT ceilings "
        "(do not include direct insurer-to-provider payments under 20 CFR "
        "§ 416.1103(a)(1) in gross income or either LTCI input)."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=265",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1103.htm",
        "https://hhs.iowa.gov/media/4015/download#page=26",
        "https://hhs.iowa.gov/media/4011/download#page=35",
        "https://hhs.iowa.gov/media/4011/download#page=49",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
