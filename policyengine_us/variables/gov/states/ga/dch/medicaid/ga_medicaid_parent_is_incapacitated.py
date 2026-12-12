from policyengine_us.model_api import *


class ga_medicaid_parent_is_incapacitated(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    defined_for = StateCode.GA
    label = "Parent has a qualifying physical or mental incapacity for Georgia Medicaid"
    documentation = (
        "The parent's medically supported impairment substantially reduces or "
        "eliminates the ability to support or care for the child and is "
        "expected to last at least 30 days."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://www.law.cornell.edu/cfr/text/45/233.90#c_1_iv",
    )
