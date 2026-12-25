from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class ar_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Arkansas Medicaid parent income limit"
    documentation = (
        "Income limit for Arkansas's parent and caretaker relative group (42 "
        "CFR 435.110) as a share of the federal poverty guideline, from the "
        "state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.AR
    reference = (
        "https://humanservices.arkansas.gov/wp-content/uploads/S14.pdf#page=3",
        "https://humanservices.arkansas.gov/wp-content/uploads/S25.pdf#page=2",
        "https://humanservices.arkansas.gov/wp-content/uploads/Quick-Reference.pdf#page=5",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ar.dhs.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.AR, p, p.amount
        )
