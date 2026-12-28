from policyengine_us.model_api import *


class household_head_start_benefits(Variable):
    value_type = float
    entity = Household
    label = "Household Head Start benefits"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Annual Head Start and Early Head Start value included in "
        "household_benefits only when "
        "gov.simulation.include_head_start_benefits_in_net_income is "
        "enabled. Each program is valued at its cost per enrollee, prorated "
        "by qualifying months, and its take-up flag defaults to true. With no "
        "take-up information, a dataset run counts every person eligible for "
        "Head Start as enrolled and leaves out Early Head Start (see "
        "early_head_start for what brings it back)."
    )

    def formula(household, period, parameters):
        p = parameters(period)
        if p.gov.simulation.include_head_start_benefits_in_net_income:
            return add(household, period, p.gov.household.household_head_start_benefits)
        else:
            return 0
