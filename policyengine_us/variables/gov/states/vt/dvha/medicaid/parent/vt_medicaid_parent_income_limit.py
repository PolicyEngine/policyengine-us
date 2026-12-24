from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.parent._dollar_income_limit import (
    medicaid_parent_dollar_income_limit,
)


class vt_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "Vermont Medicaid parent income limit"
    documentation = (
        "Income limit for Vermont's parent and caretaker relative group (42 "
        "CFR 435.110) as a share of the federal poverty guideline, from the "
        "state's dollar table by household size. The state plan lists sizes "
        "up to a maximum and no amount for an additional person, so larger "
        "families keep the national entry."
    )
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.VT
    reference = (
        # PDF pages 12-13
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/VT/VT-13-002.pdf#page=12",
        "https://www.law.cornell.edu/regulations/vermont/13-002-Code-Vt-R-13-001-002-X",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.vt.dvha.medicaid.parent.income_limit
        county = person.household("county_str", period)
        # A household with no known county gets the all-other-counties table.
        in_chittenden = county == "CHITTENDEN_COUNTY_VT"
        inside = medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.VT, p, p.chittenden_county
        )
        outside = medicaid_parent_dollar_income_limit(
            person, period, parameters, StateCode.VT, p, p.other_counties
        )
        return where(in_chittenden, inside, outside)
