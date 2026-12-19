from policyengine_us.model_api import *
from microdf import MicroSeries


class household_income_decile(Variable):
    label = "household income decile"
    documentation = "Decile of household income (person-weighted)"
    entity = Household
    definition_period = YEAR
    value_type = int

    def formula(household, period, parameters):
        income = household("household_net_income", period)
        count_people = household("household_count_people", period)
        household_weight = household("household_weight", period)
        weights = household_weight * count_people
        if weights.sum(dtype=float) == 0:
            decile = np.zeros_like(income, dtype=int)
        else:
            weighted_income = MicroSeries(income, weights=weights)
            decile = weighted_income.decile_rank().values
        # Set negatives to -1.
        # This avoids the bottom decile summing to a negative number,
        # which would flip the % change in the interface.
        return where(income < 0, -1, decile)
