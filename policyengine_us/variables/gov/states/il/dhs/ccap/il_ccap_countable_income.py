from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period

# Keep these parts in sync with each variable's adds list.
_INCOME_PARTS = {
    "pension_income": ["tax_exempt_pension_income", "taxable_pension_income"],
    "tax_exempt_pension_income": [
        "tax_exempt_public_pension_income",
        "tax_exempt_private_pension_income",
    ],
    "taxable_pension_income": [
        "taxable_public_pension_income",
        "taxable_private_pension_income",
    ],
    "interest_income": ["tax_exempt_interest_income", "taxable_interest_income"],
    "dividend_income": ["ordinary_dividend_income"],
    "ordinary_dividend_income": [
        "qualified_dividend_income",
        "non_qualified_dividend_income",
    ],
    "earned_income": [
        "employment_income",
        "self_employment_income",
        "sstb_self_employment_income",
    ],
}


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
    At each level, use the stored total if the simulation records an input
    for that variable and year, even when its parts differ by just one cent.
    """
    parts = _INCOME_PARTS.get(variable)
    if parts is None or has_input_for_period(person.simulation, variable, year):
        return _to_the_cent(person(variable, year))
    return sum(_yearly_to_the_cent(person, part, year) for part in parts)


def il_ccap_annual_countable_income(spm_unit, period, parameters):
    """Countable income for the year, added up in 64-bit from whole cents."""
    p = parameters(period).gov.states.il.dhs.ccap.income
    person = spm_unit.members

    def yearly(variable):
        return _yearly_to_the_cent(person, variable, period.this_year)

    role = person("il_ccap_resolved_family_role", period.this_year)
    member = role != role.possible_values.OUTSIDE
    # IDHS 01.02.03 exempts child earnings except for the applicant parent.
    applicant = role == role.possible_values.RESPONSIBLE
    gross_income = np.zeros(person.count, dtype=np.float64)
    for source in p.countable_income.sources:
        gross_income += yearly(source)
    child_earnings = (
        (yearly("earned_income") + yearly("farm_operations_income"))
        * person("is_child", period.this_year)
        * ~applicant
    )
    child_support_paid = yearly("child_support_expense")
    return max_(
        spm_unit.sum(
            member
            * (
                gross_income
                - child_earnings
                - child_support_paid * p.deductions.child_support_rate
            )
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
