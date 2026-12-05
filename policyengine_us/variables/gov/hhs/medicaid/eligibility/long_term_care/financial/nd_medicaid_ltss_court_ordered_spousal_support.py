from policyengine_us.model_api import *


class nd_medicaid_ltss_court_ordered_spousal_support(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "North Dakota Medicaid LTSS court-ordered spousal support"
    documentation = (
        "Monthly court-ordered or fair-hearing spousal support paid by an "
        "institutionalized North Dakota spouse to a community spouse, "
        "serving as a floor for the community spouse monthly income "
        "allowance under ND HHS Manual § 510-05-85-40 and 42 U.S.C. "
        "§ 1396r-5(d)(5)."
    )
    reference = (
        "https://www.nd.gov/dhs/policymanuals/51005/Content/510_05_85_40.htm",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
    )
    default_value = 0
