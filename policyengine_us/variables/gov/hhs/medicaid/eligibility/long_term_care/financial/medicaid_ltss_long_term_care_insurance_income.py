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
        "other countable income exceeds the cap."
    )
    reference = (
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=265",
    )

    def formula(person, period, parameters):
        # A formula stops a one-month input from carrying into later months.
        return 0
