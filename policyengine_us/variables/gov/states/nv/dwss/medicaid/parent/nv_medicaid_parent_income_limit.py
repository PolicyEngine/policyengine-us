from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class nv_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Nevada Medicaid parent income limit"
    documentation = (
        "Income limit for Nevada's parent and caretaker relative group (42 "
        "CFR 435.110) as a share of the federal poverty guideline, from the "
        "state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.NV
    reference = (
        # PDF pages 27-28
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NV/NV-13-0024-MM.pdf#page=27",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NV/NV-15-0002-MM1.pdf#page=6",
        "https://dss.nv.gov/Home/Features/eligibility/Income_Limit_Charts/",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.nv.dwss.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.NV, p, p.amount
        )
