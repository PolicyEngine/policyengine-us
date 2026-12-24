from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class wv_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "West Virginia Medicaid parent income limit"
    documentation = (
        "Income limit for West Virginia's parent and caretaker relative group "
        "(42 CFR 435.110) as a share of the federal poverty guideline, from "
        "the state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.WV
    reference = (
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/WV/WV-13-0014-MM1.pdf#page=10",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/WV/WV-13-0014-MM1.pdf#page=13",
        "https://bfa.wv.gov/media/40020/download?inline#page=398",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wv.dhhr.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.WV, p, p.amount
        )
