from policyengine_us.model_api import *


class ut_medicaid_ltss_court_ordered_spousal_support(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Utah Medicaid LTSS court-ordered spousal support"
    documentation = (
        "Monthly court-ordered spousal support paid by an institutionalized "
        "Utah spouse to a community spouse, serving as a floor for the "
        "spousal income allowance under Utah Code § 26B-3-111 and 42 U.S.C. "
        "§ 1396r-5(d)(5)."
    )
    reference = (
        "https://le.utah.gov/xcode/Title26B/Chapter3/C26B-3-S111_2024050120240501.pdf",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
    )
    default_value = 0
