from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class sd_medicaid_parent_income_limit(Variable):
    value_type = float
    entity = Person
    label = "South Dakota Medicaid parent income limit"
    unit = "/1"
    definition_period = YEAR
    defined_for = StateCode.SD
    reference = (
        "https://sdlegislature.gov/Rules/Administrative/67:46:12:08",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(d)(4)",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.sd.dss.medicaid.parent.income_limit
        parent = parameters(period).gov.hhs.medicaid.eligibility.categories.parent
        size = person("medicaid_household_size", period)
        capped_size = min_(size, p.max_household_size).astype(int)
        state_group = person.household("state_group_str", period)
        annual_fpg = fpg(size, state_group, period, parameters)
        # ARSD 67:46:12:08 adds five percent of the guidelines for the
        # family size to the listed amount.
        listed_limit = (
            p.amount[capped_size] * MONTHS_IN_YEAR / annual_fpg + parent.fpl_disregard
        )
        # The rule lists family sizes 1-10 only, so larger families keep the
        # national entry rather than an inferred amount.
        listed = size <= p.max_household_size
        return where(listed, listed_limit, parent.income_limit["SD"])
