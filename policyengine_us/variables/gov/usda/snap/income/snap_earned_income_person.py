from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    counted_pay,
)


def has_monthly_wages_this_year(simulation, period):
    # Core can carry December's value into a blank month in the next year.
    holder = simulation.get_holder("monthly_wages_outside_work_study")
    return any(
        entry.start.year == period.start.year and entry.start <= period.start
        for entry in holder.get_input_periods(simulation.branch_name)
    )


def counted_earned_sources(person, period, parameters):
    """Each person's counted monthly wages, and the counted profit of their own farm.

    Farm profit stands apart because a farm loss in the household comes off it and off
    no other source. It isn't Federal Work-Study pay, so it counts for a participant.
    """
    sources = parameters(period).gov.usda.snap.income.sources.earned
    farm_sources = ["snap_counted_farm_profit"]
    earned = add(person, period, [s for s in sources if s not in farm_sources])
    wages = max_(person("employment_income", period), 0)
    other_wages = max_(person("wages_outside_work_study", period), 0)
    participant = person("is_federal_work_study_participant", period.this_year)
    work_study_pay = participant * max_(wages - other_wages, 0)
    # A participant's entry for the month replaces the year's wages. It can be
    # more than a twelfth of them, because it is for pay in some months only.
    monthly_wages = person("monthly_wages_outside_work_study", period)
    entered = has_monthly_wages_this_year(person.simulation, period)
    counted = where(
        participant & entered & (monthly_wages >= 0),
        earned - person("employment_income", period) + monthly_wages,
        earned - work_study_pay,
    )
    entry = counted_pay(person, period, "monthly_employment_income", -1)
    counted = where(
        entry >= 0, earned - person("employment_income", period) + entry, counted
    )
    farm_profit = add(person, period, [s for s in sources if s in farm_sources])
    # All of a pupil's earnings are excluded (7 CFR 273.9(c)(7)).
    counts = ~person("snap_excluded_child_earner", period)
    return counted * counts, farm_profit * counts


class snap_earned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP earned income per person"
    documentation = (
        "Each person's monthly wages and farm profit that count for SNAP, before their "
        "counted share is applied and the household's farm losses are taken off its farm "
        "profit: none for a pupil whose "
        "earnings are excluded, only wages from other jobs for a Federal Work-Study "
        "participant (monthly_wages_outside_work_study if entered in the same calendar year, "
        "otherwise a twelfth of wages_outside_work_study), and all wages for anyone else. "
        "Self-employment income is added in snap_earned_income."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)",
        # "Earned income from work study programs that are funded under section 20
        # U.S.C. 1087uu of the Higher Education Act is excluded."
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(1)(vi)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(3)(ii)(A)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(7)",
        # Income counts "only in the month it is expected to be received, unless
        # the income is averaged".
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
    )
    unit = USD

    def formula(person, period, parameters):
        wages, farm_profit = counted_earned_sources(person, period, parameters)
        return wages + farm_profit
