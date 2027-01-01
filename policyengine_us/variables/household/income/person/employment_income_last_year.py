from policyengine_us.model_api import *

NAME = "employment_income_last_year"
# The formula applies from 2024, so earlier years hold only inputs and the
# values Core carries over from them.
FIRST_FORMULA_YEAR = 2024


class employment_income_last_year(Variable):
    value_type = float
    entity = Person
    label = "employment income last year"
    documentation = "Wages and salaries in prior year, including tips and commissions."
    unit = USD
    definition_period = YEAR

    def formula_2024(person, period, parameters):
        holder = person.get_holder(NAME)
        simulation = person.simulation
        # When Core skips storage, its fast cache can still answer last
        # year's request. Asking for older years first can change what
        # stays cached after an input changes. Keep the original order of
        # reads and Core's usual limit of ten steps in this case.
        if holder._do_not_store or (
            simulation.opt_out_cache
            and simulation.tax_benefit_system.cache_blacklist
            and NAME in simulation.tax_benefit_system.cache_blacklist
        ):
            employment_income_target = (
                parameters.calibration.gov.irs.soi.employment_income
            )
            value_last_year = employment_income_target(period.last_year)
            value_year_before_last = employment_income_target(
                period.last_year.last_year
            )
            values = person("employment_income_last_year", period.last_year)
            uprating_factor = value_last_year / value_year_before_last
            return values * uprating_factor

        employment_income_target = parameters.calibration.gov.irs.soi.employment_income

        def uprate(values, year):
            # A year's value is the year before's, uprated by the SOI wage
            # series a year earlier.
            value_last_year = employment_income_target(year.last_year)
            value_year_before_last = employment_income_target(year.last_year.last_year)
            return values * (value_last_year / value_year_before_last)

        def abolished(year):
            # In a year where a reform abolishes this variable, Core gives its
            # default value before it reads any stored value, and doesn't
            # store it. Core reads the switch the same way and treats an
            # error as "not abolished".
            try:
                return bool(parameters(year).gov.abolitions[NAME])
            except Exception:
                return False

        # Stop at the nearest value on this branch, an abolished year, or
        # 2023, the year before the formula starts.
        branch_name = simulation.branch_name
        base = period.last_year
        years_between = []
        while (
            base.start.year >= FIRST_FORMULA_YEAR
            and not abolished(base)
            and holder.get_array(base, branch_name) is None
        ):
            years_between.insert(0, base)
            base = base.last_year
        # Calculate the missing years oldest first so each can read the
        # previous year from storage. Core stores the same years and can
        # still invalidate them after an input changes. At most three wage
        # calls nest (the request, an intervening year and its prior year).
        # A monthly request adds one. This avoids both Core's nesting limit
        # and a long chain of Python calls inside a larger calculation.
        for year in years_between:
            person(NAME, year)
            if holder.get_array(year, branch_name) is None:
                # On a retry, Core may keep the result outside the holder.
                # Let Core recall it when we ask for the previous year.
                break
        return uprate(person(NAME, period.last_year), period)
