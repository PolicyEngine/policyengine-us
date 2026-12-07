from policyengine_us.model_api import *


class ma_medicaid_ltss_court_ordered_spousal_support(Variable):
    value_type = float
    entity = Person
    unit = USD
    definition_period = MONTH
    label = "Massachusetts Medicaid LTSS court-ordered spousal support"
    documentation = (
        "Monthly court-ordered spousal support paid by an institutionalized "
        "Massachusetts spouse to a community spouse, serving as a floor for "
        "the spousal-maintenance-needs deduction under 130 CMR 520.026(B)(3) "
        "and 42 U.S.C. § 1396r-5(d)(5)."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/130-CMR-520-026",
        "https://www.law.cornell.edu/uscode/text/42/1396r-5",
    )
    default_value = 0

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=np.float32)
