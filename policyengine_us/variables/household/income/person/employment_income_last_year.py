from policyengine_us.model_api import *

# The formula applies from 2024, so a chain of prior-year reads ends at 2023
# at the latest.
FIRST_FORMULA_YEAR = 2024


class employment_income_last_year(Variable):
    value_type = float
    entity = Person
    label = "employment income last year"
    documentation = "Wages and salaries in prior year, including tips and commissions."
    unit = USD
    definition_period = YEAR

    def formula_2024(person, period, parameters):
        employment_income_target = parameters.calibration.gov.irs.soi.employment_income
        value_last_year = employment_income_target(period.last_year)
        value_year_before_last = employment_income_target(period.last_year.last_year)
        # Each year reads the year before, until it reaches an input, a stored
        # year or 2023. Core stops a variable that nests itself more than
        # `max_spiral_loops` times (ten by default) and uses its default value,
        # so a longer chain would give zero. The chain reads only this variable
        # and parameters, so let it reach 2023 while it runs. Calculations of
        # this variable already open on this branch count toward the limit.
        simulation = person.simulation
        already_open = sum(
            frame["name"] == "employment_income_last_year"
            and frame["branch_name"] == simulation.branch_name
            for frame in simulation.tracer.stack
        )
        reach = already_open + period.start.year - FIRST_FORMULA_YEAR + 1
        limit = simulation.max_spiral_loops
        simulation.max_spiral_loops = max(limit, reach)
        try:
            values = person("employment_income_last_year", period.last_year)
        finally:
            simulation.max_spiral_loops = limit
        uprating_factor = value_last_year / value_year_before_last
        return values * uprating_factor
