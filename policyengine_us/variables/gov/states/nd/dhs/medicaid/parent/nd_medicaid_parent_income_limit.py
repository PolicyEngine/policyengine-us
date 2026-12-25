from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class nd_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "North Dakota Medicaid parent income limit"
    documentation = (
        "Income limit for North Dakota's parent and caretaker relative group "
        "(42 CFR 435.110) as a share of the federal poverty guideline, from "
        "the state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.ND
    reference = (
        # PDF pages 14-15
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/ND/ND-13-0017-MM1.pdf#page=14",
        "https://www.nd.gov/dhs/policymanuals/51003/Content/510-03-85-40.htm",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nd.dhs.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.ND, p, p.amount
        )
