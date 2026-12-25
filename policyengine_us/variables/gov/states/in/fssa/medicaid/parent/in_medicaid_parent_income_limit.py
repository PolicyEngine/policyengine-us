from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class in_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Indiana Medicaid parent income limit"
    documentation = (
        "Income limit for Indiana's parent and caretaker relative group (42 "
        "CFR 435.110) as a share of the federal poverty guideline, from the "
        "state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.IN
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/IN/IN-13-001-MM1.pdf#page=6",
        # PDF pages 5-6
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/IN/IN-15-013.pdf#page=5",
        # PDF pages 14-15
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3000.pdf#page=14",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["in"].fssa.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.IN, p, p.amount
        )
