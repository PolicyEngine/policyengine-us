from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.usda.snap.eligibility.work_requirements.unemployment_compensation_months import (
    entered_months,
    months_of_receipt,
)
from policyengine_us.variables.gov.usda.snap.income.snap_counts_pay_by_month import (
    counted_pay,
    entered_pay,
)


def monthly_unemployment(person, period):
    """Average total compensation over a confirmed period of receipt."""
    year = period.this_year
    simulation = person.simulation
    total = np.round(
        person("total_unemployment_compensation", year).astype(np.float64), 2
    )
    average = total / MONTHS_IN_YEAR
    # An imputed or carried start can establish an exemption but cannot
    # date the income.
    start_name = "unemployment_compensation_start_month"
    if simulation.is_over_dataset or not has_input_for_period(
        simulation, start_name, year
    ):
        return average
    start = person(start_name, year)
    months = months_of_receipt(person, year)
    known = (
        (total > 0)
        & (start > 0)
        & (months > 0)
        & (months < MONTHS_IN_YEAR)
        & (start + months <= MONTHS_IN_YEAR + 1)
    )
    entered = entered_months(person, year)
    known &= entered | (person("weeks_unemployed", year) > 0)
    # A complete monthly record says when the pay came, so it isn't dated again.
    known &= ~entered_pay(person, year, "monthly_unemployment_compensation")
    if not known.any():
        return average
    # Somebody who was laid off has wages in the other months. Wages entered for
    # the year count a twelfth in every month, so dating only the benefits would
    # add both together in the months of the claim.
    pay = add(person, year, ["employment_income", "self_employment_income"])
    known &= pay == 0
    # Calculated SSI is a yearly average too (see snap_counts_pay_by_month).
    known &= ~person.spm_unit.any(person("is_ssi_aged_blind_disabled", year))
    # Check every month so conflicting receipt flags keep the annual
    # average throughout the year.
    for month in year.get_subperiods(MONTH):
        expected = (start <= month.start.month) & (month.start.month < start + months)
        known &= person("is_receiving_unemployment_compensation", month) == expected
    receiving = person("is_receiving_unemployment_compensation", period)
    return where(known, receiving * total / max_(months, 1), average)


def excludes_account_interest(person, period, parameters):
    """Whether the person's state leaves account interest out of SNAP income."""
    # 7 CFR 273.9(c)(19): a state may exclude income its TANF or Medicaid
    # programs exclude. Ohio excludes "any interest income from savings or
    # other financial accounts" (Ohio Adm. Code 5101:4-4-13(I)(7)).
    # NOTE: interest_income also includes bond interest, which the model
    # does not separate from account interest, so all of it is excluded.
    state = person.household("state_code_str", period)
    excluded = parameters(period).gov.usda.snap.income.account_interest_excluded
    return excluded[state].astype(bool)


def unearned_source(person, period, source):
    if source == "strike_benefits":
        # 7 CFR 273.9(b)(2)(ii) counts strike pay, but (c)(1) excludes goods.
        total = person(source, period.this_year)
        goods = person("strike_benefits_in_kind", period.this_year)
        return (total - clip(goods, 0, max_(total, 0))) / MONTHS_IN_YEAR
    if source != "total_unemployment_compensation":
        return add(person, period, [source])
    # A complete monthly record counts in its months where
    # snap_counts_pay_by_month allows it, and as the year's average elsewhere.
    # Without one, a dated claim counts in its months, then the average.
    amount = monthly_unemployment(person, period)
    return counted_pay(person, period, "monthly_unemployment_compensation", amount)


def calculated_unearned_income(person, period, parameters):
    """The person's counted unearned income, added up from its sources."""
    p = parameters(period).gov.usda.snap.income
    unearned = 0
    for source in p.sources.unearned:
        unearned = unearned + unearned_source(person, period, source)
    if "interest_income" not in p.sources.unearned:
        return unearned
    excluded = excludes_account_interest(person, period, parameters)
    return unearned - excluded * person("interest_income", period)


class snap_unearned_income_person(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "SNAP unearned income per person"
    documentation = (
        "Supply unemployment_compensation_start_month and weeks_unemployed "
        "for the year. Weeks looking for work can exceed weeks paid, so enter "
        "unemployment_compensation_months directly when the paid span differs. "
        "The dates move the income only for a person without wages or "
        "self-employment income in that year."
    )
    reference = (
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(c)(3)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)",
        "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(c)(19)",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5101:4-4-13",
    )
    unit = USD

    def formula(person, period, parameters):
        return calculated_unearned_income(person, period, parameters)
