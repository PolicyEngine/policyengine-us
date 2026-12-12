"""A couple's unearned income under a state's Medicaid rules for aged, blind, or disabled people."""

from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
)


def medicaid_senior_or_disabled_marital_unearned_income(person, period):
    """A person's unearned income, combined with a spouse's as SSI combines it.

    It holds the interest and dividends SSI excludes where the state counts
    them. A supplied ssi_marital_unearned_income is used as given, as SSI
    uses it.
    """
    supplied = monthly_input(person, period, "ssi_marital_unearned_income")
    if supplied is not None:
        return supplied
    return _ssi_couple_income(
        person, period, "medicaid_senior_or_disabled_unearned_income"
    )
