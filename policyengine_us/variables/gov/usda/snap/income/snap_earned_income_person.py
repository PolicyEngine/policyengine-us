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


class snap_earned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP earned income per person"
    documentation = (
        "Each person's monthly wages that count for SNAP: none for a pupil whose "
        "earnings are excluded, only those from other jobs for a Federal Work-Study "
        "participant (monthly_wages_outside_work_study if entered in the same calendar year, "
        "otherwise a twelfth of wages_outside_work_study), and all for anyone else. "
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
        sources = parameters(period).gov.usda.snap.income.sources.earned
        earned = add(person, period, sources)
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
        excluded_child = person("snap_excluded_child_earner", period)
        return counted * ~excluded_child
