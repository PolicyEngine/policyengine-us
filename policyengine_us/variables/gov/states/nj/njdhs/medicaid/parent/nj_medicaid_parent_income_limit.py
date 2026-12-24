from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class nj_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "New Jersey Medicaid parent income limit"
    documentation = (
        "Income limit for New Jersey's parent and caretaker relative group "
        "(42 CFR 435.110) as a share of the federal poverty guideline, from "
        "the state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.NJ
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NJ/NJ-13-0011-MM1.pdf#page=38",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NJ/NJ-13-0011-MM1.pdf#page=33",
        "https://www.nj.gov/humanservices/dmahs/documents/providers-stakeholders/resources/medicaid/2026/26-03_Income_Eligibility_Standards_Effective_January-1-2026.pdf#page=3",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nj.njdhs.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.NJ, p, p.amount
        )
