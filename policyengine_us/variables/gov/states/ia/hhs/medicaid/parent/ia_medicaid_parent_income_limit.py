from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class ia_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Iowa Medicaid parent income limit"
    documentation = (
        "Income limit for Iowa's parent and caretaker relative group (42 CFR "
        "435.110) as a share of the federal poverty guideline, from the "
        "state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/rule/11-26-2025.441.75.74.pdf",
        # PDF pages 90-91
        "https://www.legis.iowa.gov/docs/iac/chapter/04-30-2025.441.75.pdf#page=90",
        # PDF pages 7-8
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/IA/IA-13-0026-MM1.pdf#page=7",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.hhs.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.IA, p, p.amount
        )
