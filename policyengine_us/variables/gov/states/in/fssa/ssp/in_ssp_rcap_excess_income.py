from policyengine_us.model_api import *


class in_ssp_rcap_excess_income(Variable):
    value_type = float
    entity = Person
    label = "Indiana RCAP monthly income above the facility ceiling"
    definition_period = MONTH
    defined_for = StateCode.IN
    reference = (
        "https://openindianalaw.org/code/12-10-6-2.1",
        "https://openindianalaw.org/code/12-10-6-1",
        "https://www.in.gov/fssa/ddars/files/RCAP-Provider-Guide.pdf#page=10",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_2800.pdf#page=10",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_3400.pdf#page=12",
    )
    unit = USD
    documentation = (
        "The ceiling is tested against a month's income (IC 12-10-6-2.1(g)). "
        "Without monthly entries that is a twelfth of the year's. If a "
        "resident's income changes during the year, enter "
        "ssi_marital_earned_income for wages or ssi_marital_unearned_income "
        "for other income in all twelve months. They count here only if they "
        "add up, to the cent, to the year's amount for the same resident."
    )

    def formula_2014_06_01(person, period, parameters):
        p = parameters(period)
        ssp = p.gov.states["in"].fssa.ssp
        limits = ssp.rcap.gross_income_limit
        arrangement = person("in_ssp_living_arrangement", period)
        licensed = arrangement == arrangement.possible_values.LICENSED_RESIDENTIAL
        ceiling = where(licensed, limits.licensed, limits.county_home)

        # Restore annual cents by source before adding or averaging.
        year = period.this_year
        earned_sources = p.gov.ssa.ssi.income.sources.earned
        earnings_by_source = [
            max_(_cents(person(source, year)), 0)
            for source in (*earned_sources, "farm_operations_income")
        ]
        earned = sum(earnings_by_source)
        unearned_by_source = [
            max_(_cents(person(source, year)), 0)
            for source in p.gov.ssa.ssi.income.sources.unearned
        ]
        unearned = sum(unearned_by_source)
        earnings = _in_month(person, period, "ssi_marital_earned_income", earned)
        other_income = _in_month(
            person, period, "ssi_marital_unearned_income", unearned
        )
        expenses = max_(_cents(person("in_ssp_rcap_work_expenses", period)), 0)
        retained_tax = max_(_cents(person("in_ssp_rcap_retained_tax", period)), 0)
        allowance = limits.earned_share * max_(
            earnings - limits.earned_offset * 100 - expenses, 0
        )
        monthly = (
            earnings
            + other_income
            + _cents(person("ssi", period))
            - ssp.personal_needs_allowance * 100
            - allowance
            - retained_tax
        )
        excess = monthly - _cents(ceiling)
        # Report only excesses greater than one tenth of a cent.
        return where(excess > 0.1, excess / 100, 0)


def _in_month(person, period, name, yearly):
    """The month's cents if the year's months add up to it, or else a twelfth.

    The twelve months of someone without monthly entries, of a couple's
    combined income and of a resident beside another one who enters months
    don't add up to that person's own year, unless every month is a twelfth.
    """
    months = period.this_year.get_subperiods(MONTH)
    amounts = np.array([_cents(person(name, month)) for month in months])
    adds_up = amounts.sum(axis=0) == yearly
    own_month = max_(amounts[period.start.month - 1], 0)
    return where(adds_up, own_month, yearly / MONTHS_IN_YEAR)


def _cents(amount):
    return np.rint(amount.astype(float) * 100)
