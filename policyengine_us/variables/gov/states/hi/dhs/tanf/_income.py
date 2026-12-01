from policyengine_us.model_api import add, max_, np


def monthly_income_by_source(person, period, parameters, kind):
    aggregate = f"tanf_gross_{kind}_income"
    if period in person.get_holder(aggregate).get_input_periods(
        person.simulation.branch_name
    ):
        # An explicit aggregate input supplies one reported amount.
        return np.floor(person(aggregate, period))

    # The shared source list begins in July 2010. Use its first list for
    # earlier Hawaii months that use these income rules.
    source_date = max(str(period.start), "2010-07-01")
    sources = parameters(source_date).gov.hhs.tanf.cash.income.sources
    return sum(np.floor(add(person, period, [name])) for name in getattr(sources, kind))


def after_earned_income_disregard(gross, deductions, rate):
    gross = gross.astype(float)
    standard = np.floor(np.round(gross * deductions.standard_rate, 8))
    remainder = max_(gross - standard - deductions.flat_amount, 0)
    disregard = np.floor(np.round(remainder * rate, 8))
    return remainder - disregard


def is_full_time_employed(person, period, eligibility):
    year = period.this_year
    return (
        person("weekly_hours_worked_before_lsr", year)
        >= eligibility.full_time_weekly_hours
    ) | (person("monthly_hours_worked", year) >= eligibility.full_time_monthly_hours)
