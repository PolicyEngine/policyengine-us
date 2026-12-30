from policyengine_us.model_api import *


class emergency_medicaid_federal_cost(Variable):
    value_type = float
    entity = Person
    label = "Federal cost of emergency Medicaid"
    definition_period = MONTH
    unit = USD
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
        "https://uscode.house.gov/us/usc/t42/s1396d/",
    )
    documentation = "Use the monthly regular match unless a higher adult matching rate is verified and permitted in the service month."

    def formula(person, period, parameters):
        amount = person("emergency_medicaid_cost", period)
        if not amount.any():
            return 0
        p = parameters(period).gov.hhs.medicaid
        state = person.household("state_code", period.this_year)
        regular = p.cost_share.fmap[state]
        if p.emergency_medicaid.regular_match_cap:
            return amount * regular
        category = person("medicaid_category", period.this_year)
        expansion = (category == category.possible_values.ADULT) & person(
            "emergency_medicaid_newly_eligible_adult", period
        )
        return amount * where(expansion, p.cost_share.expansion_fmap, regular)
