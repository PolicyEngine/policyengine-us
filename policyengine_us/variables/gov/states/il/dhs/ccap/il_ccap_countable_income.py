from policyengine_us.model_api import *


def _to_the_cent(amount):
    """Read a stored 32-bit yearly amount to the nearest cent.

    Above $131,072 two cents can share one stored number. Take the lower, so
    that a family exactly at its limit isn't put above it.
    """
    cents = np.round(amount.astype(np.float64) * 100)
    cent_below = (cents - 1) / 100
    return where(cent_below.astype(np.float32) == amount, cent_below, cents / 100)


def _yearly_to_the_cent(person, variable, year):
    """Read a person's yearly amount to the cent, part by part if it is a sum.

    The stored 32-bit sum of two pensions can read a cent high or low. Reading
    each part to the cent and adding the parts in 64-bit gives the true total.
    A total that was entered itself stays the total.
    """
    stored = person(variable, year)
    parts = person.simulation.tax_benefit_system.get_variable(variable).adds
    if not isinstance(parts, list):
        return _to_the_cent(stored)
    # A calculated total is within two 32-bit steps of its stored parts' sum.
    stored_parts = sum(person(part, year).astype(np.float64) for part in parts)
    entered = np.abs(stored_parts - stored) > 2 * np.spacing(np.abs(stored))
    parts_to_the_cent = sum(_yearly_to_the_cent(person, part, year) for part in parts)
    return where(entered, _to_the_cent(stored), parts_to_the_cent)


def il_ccap_annual_countable_income(spm_unit, period, parameters):
    """Countable income for the year, added up in 64-bit from whole cents."""
    p = parameters(period).gov.states.il.dhs.ccap.income
    person = spm_unit.members

    def yearly(variable):
        return _yearly_to_the_cent(person, variable, period.this_year)

    gross_income = sum(yearly(source) for source in p.countable_income.sources)
    child_earnings = (
        yearly("earned_income") + yearly("farm_operations_income")
    ) * person("is_child", period.this_year)
    child_support_paid = yearly("child_support_expense")
    return max_(
        spm_unit.sum(
            gross_income
            - child_earnings
            - child_support_paid * p.deductions.child_support_rate
        ),
        0,
    )


class il_ccap_countable_income(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Illinois Child Care Assistance Program (CCAP) countable income"
    definition_period = MONTH
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=10163",
        "https://www.dhs.state.il.us/page.aspx?item=10160",
    )
    defined_for = StateCode.IL

    def formula(spm_unit, period, parameters):
        return (
            il_ccap_annual_countable_income(spm_unit, period, parameters)
            / MONTHS_IN_YEAR
        )
