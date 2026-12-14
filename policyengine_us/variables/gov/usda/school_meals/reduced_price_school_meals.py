from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.school_meals.school_meal_daily_subsidy import (
    school_meal_annual_daily_rate,
    school_meal_daily_rate,
    school_meal_values_reform_changed,
)


class reduced_price_school_meals(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    defined_for = "takes_up_school_meals_if_eligible"
    label = "reduced price school meals"
    unit = USD
    documentation = (
        "Value of school meals served at the reduced price. When a state "
        "policy makes only breakfast or only lunch free, the other meal's "
        "value stays here."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2026-07-16/pdf/2026-14252.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        simulation = spm_unit.simulation
        system = simulation.tax_benefit_system
        # The weights below keep the full year when a reform changes a meal
        # value or a caller supplies the daily subsidy. Unless a reform
        # changes one, calculate the daily subsidy first, so that a branch
        # that supplies it later drops this value.
        if not school_meal_values_reform_changed(system, period):
            spm_unit("school_meal_daily_subsidy", period)
        # A supplied free meal value, or one a reform changes, says nothing
        # about the months, so the weights keep the full year, as on main:
        # a family with free meals all year then gets no reduced-price meals.
        # Unless a reform changes it, calculate the free meal value first,
        # for the same reason as the daily subsidy.
        free_changed = reform_changed_variable(system, "free_school_meals", period)
        if not free_changed:
            spm_unit("free_school_meals", period)
        full_year = free_changed or has_input_for_period(
            simulation, "free_school_meals", period
        )
        rate = school_meal_daily_rate if full_year else school_meal_annual_daily_rate
        # Weight each school child's reduced-price meals by their net value.
        reduced_value = rate(spm_unit, period, parameters, net=True, tier="REDUCED")
        total_value = rate(spm_unit, period, parameters, net=True)
        reduced_share = np.divide(
            reduced_value,
            total_value,
            out=np.zeros_like(total_value),
            where=total_value > 0,
        )
        return reduced_share * spm_unit("school_meal_net_subsidy", period)
