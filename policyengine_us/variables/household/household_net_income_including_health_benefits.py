from policyengine_us.model_api import *


class household_net_income_including_health_benefits(Variable):
    value_type = float
    entity = Household
    label = "Net income including health benefits"
    definition_period = YEAR
    unit = USD

    def formula(household, period, parameters):
        net = household("household_net_income", period)
        health = household("healthcare_benefit_value", period)
        # The refundable credit is already in household net income.
        overlap = add(household, period, ["premium_tax_credit_in_force"])
        p = parameters(period).gov
        if (
            p.simulation.include_health_benefits_in_net_income
            and "household_health_benefits" in p.household.household_benefits
            and "part_d_lis" in p.household.household_health_benefits
        ):
            overlap = overlap + add(household, period, ["part_d_lis"])
        return net + health - overlap
