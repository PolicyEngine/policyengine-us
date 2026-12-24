from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class or_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Oregon Medicaid parent income limit"
    documentation = (
        "Income limit for Oregon's parent and caretaker relative group (42 "
        "CFR 435.110) as a share of the federal poverty guideline, from the "
        "state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.OR
    reference = (
        # PDF pages 3-4
        "https://www.oregon.gov/oha/HSD/OHP/Policies/200-0315-030126.pdf#page=3",
        "https://oregon.gov/odhs/transmittals/oeptransmittals/pt24007.pdf",
        "https://www.oregon.gov/odhs/transmittals/oeptransmittals/pt26005.pdf#page=5",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states["or"].oha.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.OR, p, p.amount
        )
