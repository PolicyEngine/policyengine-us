from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class ok_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Oklahoma Medicaid parent income limit"
    documentation = (
        "Income limit for Oklahoma's parent and caretaker relative group (42 "
        "CFR 435.110) as a share of the federal poverty guideline, from the "
        "state's dollar table by household size. The state plan lists sizes "
        "up to a maximum and no amount for an additional person, so larger "
        "families keep the national entry."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.OK
    reference = (
        # PDF pages 103-104
        "https://oklahoma.gov/content/dam/ok/en/okhca/docs/about/state-plan/State%20Plan%2004.05.2021.pdf#page=103",
        "https://oklahoma.gov/ohca/individuals/mysoonercare/apply-for-soonercare-online/eligibility/income-guidelines.html",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ok.ohca.medicaid.parent.income_limit
        return medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.OK, p, p.amount
        )
