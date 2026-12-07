from policyengine_us.model_api import *


class mt_medicaid_ltss_court_ordered_spousal_support(Variable):
    value_type = float
    entity = Person
    label = "Montana Medicaid LTSS court-ordered spousal support"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly court-ordered support payable by the Montana institutionalized "
        "spouse to the community spouse, establishing a statutory floor on the "
        "Community Spouse Monthly Income Allowance under 42 U.S.C. "
        "§ 1396r-5(d)(5) and ARM 37.82.1320(4)(f) when actually made available. "
        "Resets to 0 in unspecified months."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t42/s1396r-5/",
        "https://rules.mt.gov/gateway/RuleNo.asp?RN=37%2E82%2E1320",
    )

    def formula(person, period, parameters):
        return 0
