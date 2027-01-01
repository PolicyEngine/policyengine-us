"""A couple's unearned income under a state's Medicaid rules for aged, blind, or disabled people."""

from policyengine_us.variables.gov.hhs.medicaid.income._applies_ssi_support_rule import (
    applies_ssi_support_rule,
)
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

    One-third of a child's support payments stays out, as in SSI (20 CFR
    416.1124(c)(11)). 42 CFR 435.601(b)(2) applies SSI's methods outside the
    209(b) states. Of those, Minnesota (EPM 2.3.3.3.2.2) and Virginia
    (M0530.020 A) name the same third.
    NOTE: The other 209(b) states keep the full amount here. Their own child
    support rules, such as the first $50 a month in 89 Ill. Adm. Code
    120.335(c)(7), are not modeled.
    """
    supplied = monthly_input(person, period, "ssi_marital_unearned_income")
    if supplied is not None:
        return supplied
    return _ssi_couple_income(
        person, period, "medicaid_senior_or_disabled_unearned_income"
    ) - applies_ssi_support_rule(person, period, ["MN", "VA"]) * person(
        "ssi_child_support_exclusion", period
    )
