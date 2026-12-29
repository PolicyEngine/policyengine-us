from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.hi.tax.payroll.temporary_disability_insurance.hi_temporary_disability_insurance_covered_employment import (
    HawaiiTDIEmploymentCoverage,
)


ELECTIVE_DEFERRALS = (
    "traditional_401k_contributions",
    "traditional_403b_contributions",
    "roth_401k_contributions",
    "roth_403b_contributions",
)


def has_input(simulation, variable, period):
    holder = simulation.get_holder(variable)
    return period in holder.get_input_periods(simulation.branch_name)


def previous_year_covered_employment(person, last_year):
    simulation = person.simulation
    covered = True
    if any(
        has_input(simulation, variable, last_year)
        for variable in ("state_code", "state_name", "state_fips")
    ):
        state = person.household("state_code", last_year)
        # If only other households entered a state for that year, the model
        # stores its default, California, for this one.
        blank = (state == StateCode.CA) & ~person.household(
            "state_was_entered", last_year
        )
        covered = (state == StateCode.HI) | blank

    variable = "hi_temporary_disability_insurance_covered_employment"
    if has_input(simulation, variable, last_year):
        reported = person(variable, last_year)
        covered = where(
            reported == HawaiiTDIEmploymentCoverage.UNKNOWN,
            covered,
            reported == HawaiiTDIEmploymentCoverage.COVERED,
        )
    return covered


def previous_year_wages(person, period, parameters):
    """Net prior pay before labor supply responses, regardless of residency."""
    last_year = period.last_year
    excluded = parameters(
        last_year
    ).gov.states.hi.tax.payroll.temporary_disability_insurance.excluded_payments
    if last_year.start.year >= FIRST_MODELED_YEAR:
        pay = person("employment_income_before_lsr", last_year)
        excluded_pay = add(person, last_year, excluded)
    else:
        simulation = person.simulation

        def historical_payment(variable):
            if has_input(simulation, variable, last_year):
                return person(variable, last_year)
            if variable in ELECTIVE_DEFERRALS and has_input(
                simulation, f"{variable}_desired", last_year
            ):
                return person(variable, last_year)
            return person.empty_array()

        pay = historical_payment("employment_income_before_lsr")
        excluded_pay = sum(historical_payment(variable) for variable in excluded)
    return max_(pay - excluded_pay, 0)


class hi_temporary_disability_insurance_qualified(Variable):
    value_type = bool
    entity = Person
    label = "Wages count toward the Hawaii temporary disability insurance contribution"
    documentation = (
        "HRS 392-43(b)(1) counts wages from a payroll period only if the prior "
        "52 weeks hold enough wages and enough weeks with enough paid hours. "
        "This annual proxy passes a worker in either of two ways. The first "
        "tests the simulation year's wages, weeks worked and usual weekly "
        "hours, and there zero weeks or zero hours mean the value went "
        "unreported, so that part of the test passes. The second tests the "
        "previous year's wages, weeks worked and usual weekly hours, and it "
        "needs all three on file. Positive covered pay can reach the minimum "
        "with evenly distributed current wages before the last payroll. "
        "Current NOT_COVERED overrides both tests. "
        "A single year of inputs leaves the previous "
        "year at zero, so a worker with a short year and no history on file "
        "does not pass. The previous year's wages leave out what the wage "
        "definition leaves out, such as military basic pay. The previous-year "
        "test uses reported covered employment or the household's reported state "
        "for that year. With neither input, the model assumes Hawaii employment. "
        "Previous pay comes from employment_income_before_lsr, where Simulation "
        "stores scenario employment_income inputs. Before 2015, the calculation "
        "uses that year's supplied pay and exclusions and also calculates "
        "elective deferrals from that year's supplied requests. Supplied actual "
        "contributions take precedence. Weeks and hours count all work, "
        "self-employment included. Usual weekly hours "
        "stand in for each week's hours, so a worker whose usual hours fall "
        "under the minimum does not pass even with enough qualifying weeks."
    )
    definition_period = YEAR
    defined_for = StateCode.HI
    reference = (
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0392/HRS_0392-0004.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0392/HRS_0392-0043.htm",
        "https://data.capitol.hawaii.gov/hrscurrent/Vol07_Ch0346-0398/HRS0392/HRS_0392-0043_0005.htm",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.states.hi.tax.payroll.temporary_disability_insurance.qualification
        wages = person("hi_temporary_disability_insurance_wages", period)
        weeks = person("weeks_worked", period)
        hours = person("weekly_hours_worked_before_lsr", period)
        meets_wages = wages >= p.minimum_wages
        meets_weeks = (weeks == 0) | (weeks >= p.minimum_weeks)
        meets_hours = (hours == 0) | (hours >= p.minimum_weekly_hours)
        passes_in_year = meets_wages & meets_weeks & meets_hours
        # The previous year passes only on positive evidence, because zero
        # there means no history on file. Weeks and hours count all work, so
        # that year's wages must be positive: a year of military
        # basic pay or self-employment holds no Hawaii covered wages.
        last_year = period.last_year
        weeks_last_year = person("weeks_worked", last_year)
        hours_last_year = person("weekly_hours_worked_before_lsr", last_year)
        wages_last_year = previous_year_wages(person, period, parameters)
        # Recover cents separately before combining float32 amounts. Compare
        # after multiplying by weeks so the last payroll is excluded exactly.
        prior_cents = round_(wages_last_year.astype(float) * 100)
        current_cents = round_(wages.astype(float) * 100)
        clears_by_last_payroll = (
            (prior_cents > 0)
            & (weeks > 1)
            & (
                current_cents * (weeks - 1)
                >= (p.minimum_wages * 100 - prior_cents) * weeks
            )
        )
        passes_last_year = (
            previous_year_covered_employment(person, last_year)
            & ((wages_last_year >= p.minimum_wages) | clears_by_last_payroll)
            & (weeks_last_year >= p.minimum_weeks)
            & (hours_last_year >= p.minimum_weekly_hours)
        )
        qualified = passes_in_year | passes_last_year
        coverage = "hi_temporary_disability_insurance_covered_employment"
        if p.minimum_weeks > 0 and has_input(person.simulation, coverage, period):
            return qualified & (
                person(coverage, period) != HawaiiTDIEmploymentCoverage.NOT_COVERED
            )
        return qualified
