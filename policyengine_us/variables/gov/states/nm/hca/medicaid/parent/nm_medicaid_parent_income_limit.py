from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class nm_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "New Mexico Medicaid parent income limit"
    documentation = (
        "Income limit for New Mexico's parent and caretaker relative group "
        "(42 CFR 435.110) as a share of the federal poverty guideline, from "
        "the state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.NM
    reference = (
        # PDF pages 11-12
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NM/NM-13-0022-MM2.pdf#page=11",
        "https://www.law.cornell.edu/regulations/new-mexico/N-M-Admin-Code-SS-8.291.430.11",
        "https://www.hca.nm.gov/sites/default/files/wp/MAD-222-Final-2026.pdf",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nm.hca.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.NM, p, p.amount
        )
