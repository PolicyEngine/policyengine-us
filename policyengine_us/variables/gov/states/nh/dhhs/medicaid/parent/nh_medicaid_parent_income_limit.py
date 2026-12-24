from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class nh_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "New Hampshire Medicaid parent income limit"
    documentation = (
        "Income limit for New Hampshire's parent and caretaker relative group "
        "(42 CFR 435.110) as a share of the federal poverty guideline, from "
        "the state's dollar table by household size. The state plan lists "
        "sizes up to a maximum and no amount for an additional person, so "
        "larger families keep the national entry."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.NH
    reference = (
        # PDF pages 10-11
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NH/NH-13-0017-MM1.pdf#page=10",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NH/NH-13-0017-MM1.pdf#page=14",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nh.dhhs.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.NH, p, p.amount
        )
