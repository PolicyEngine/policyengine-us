from policyengine_us.model_api import *


def _to_the_cent(amount):
    """Read a stored 32-bit yearly amount to the nearest cent.

    Above $131,072 two cents can share one stored number. Take the lower, so
    that a family exactly at its limit isn't put above it.
    """
    cents = np.round(amount.astype(np.float64) * 100)
    cent_below = (cents - 1) / 100
    return where(cent_below.astype(np.float32) == amount, cent_below, cents / 100)


def il_ccap_annual_countable_income(spm_unit, period, parameters):
    """Countable income for the year, added up in 64-bit from whole cents."""
    p = parameters(period).gov.states.il.dhs.ccap.income
    person = spm_unit.members

    def yearly(variable):
        return _to_the_cent(person(variable, period.this_year))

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
