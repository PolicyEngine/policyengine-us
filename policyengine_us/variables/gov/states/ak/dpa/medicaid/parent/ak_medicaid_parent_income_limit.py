from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class ak_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Alaska Medicaid parent income limit"
    documentation = (
        "Income limit for Alaska's parent and caretaker relative group (42 "
        "CFR 435.110) as a share of the federal poverty guideline, from the "
        "state's dollar table by household size."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.AK
    reference = (
        "http://dpaweb.hss.state.ak.us/POLICY/PDF/Medicaid-Standards.pdf#page=1",
        "http://dpaweb.hss.state.ak.us/manuals/MAGI2/addenda/addendum-1_magi_medicaid_income_standards.htm",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/AK/AK-14-004-MM1.pdf#page=7",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dpa.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.AK, p, p.amount
        )
