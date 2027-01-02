"""Income for Medicaid's aged, blind or disabled budgets (42 CFR 435.601)."""

from policyengine_us.variables.gov.hhs.medicaid.income._applies_ssi_support_rule import (
    applies_ssi_support_rule,
)
from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_student_exclusion import (
    ssi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._monthly_input import (
    monthly_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ism.ssi_in_kind_support_month import (
    SSIInKindSupportMonth,
    _support_periods,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.ssi_blind_or_disabled_working_student_exclusion_monthly import (
    ssi_student_budget_earnings,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_income,
    _ssi_couple_total,
    _ssi_spouse_index,
    ssi_abd_couple,
    ssi_separate_budgets,
)


def medicaid_senior_or_disabled_marital_unearned_income(person, period, couple):
    """A person's unearned income, combined for two aged, blind or disabled spouses.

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
        person,
        period,
        "medicaid_senior_or_disabled_unearned_income",
        couple_computation=couple,
    ) - applies_ssi_support_rule(person, period, ["MN", "VA"]) * person(
        "ssi_child_support_exclusion", period
    )


def medicaid_marital_earned_income(person, period, parameters, couple):
    """Apply a single student exclusion to the same spouses' combined wages."""
    earned = monthly_input(person, period, "ssi_marital_earned_income")
    if earned is None:
        # As in ssi_marital_earned_income, a spouse's excess business loss comes
        # off (POMS SI 00820.210 B.2.c), except in a month with separate budgets.
        earned = where(
            ssi_separate_budgets(person, period),
            max_(person("ssi_earned_income", period), 0),
            _ssi_couple_income(
                person,
                period,
                "ssi_earned_income_after_spousal_loss",
                couple_computation=couple,
            ),
        )
    name = "ssi_blind_or_disabled_working_student_exclusion_monthly"
    eligible = person(
        "is_ssi_blind_or_disabled_working_student_exclusion_eligible", period.this_year
    )
    if (
        np.any(couple & (eligible > 0))
        and monthly_input(person, period, name) is None
        and annual_input(
            person, period, "ssi_blind_or_disabled_working_student_exclusion"
        )
        is None
    ):
        # POMS SI 00820.510 E.2 pools the spouses' monthly and yearly limits.
        individual = ssi_student_exclusion(
            person,
            period,
            parameters,
            lambda month: ssi_student_budget_earnings(person, month),
            couple_test=ssi_abd_couple,
        )
        exclusion = where(
            couple, _ssi_couple_total(person, period, individual), individual
        )
    else:
        exclusion = _ssi_couple_income(person, period, name, couple_computation=couple)
    return max_(0, earned - exclusion)


def medicaid_in_kind_support(person, period, parameters, couple):
    """Use one couple PMV, regardless of SSI's individual or deemed amounts."""
    ism = person("ssi_in_kind_support_and_maintenance_monthly", period)
    if not np.any(couple & (ism > 0)):
        return ism
    # Honor supplied amounts. For a computed budget, the couple PMV is
    # already the unit amount (20 CFR 416.1140), even if SSI itself uses
    # the individual or deemed rate. A lower actual value rebuts the PMV.
    for name in ("ssi_in_kind_support_and_maintenance", "ssi_pmv_amount"):
        if (
            annual_input(person, period, name) is not None
            or monthly_input(person, period, f"{name}_monthly") is not None
        ):
            return ism
    p = parameters(period).gov.ssa.ssi
    pmv = p.amount.couple * p.income.ism.pmv_fbr_fraction + p.income.exclusions.general
    actual = person("ssi_shelter_support_value", period)
    # Follow SSI’s income month, including the first months after a stop.
    second_month = (
        person("ssi_in_kind_support_month", period.this_year)
        == SSIInKindSupportMonth.SECOND_MONTH_BEFORE
    )
    if np.any(second_month):
        for month, selected in _support_periods(person, period, second_month):
            actual = where(selected, person("ssi_shelter_support_value", month), actual)
    # 416.1147(c): either spouse can report the whole couple value.
    partner = np.maximum(_ssi_spouse_index(person, period), 0)
    applies = person("ssi_pmv_applies", period)
    actual = where(applies, actual, 0)
    actual = max_(actual, actual[partner])
    couple_ism = where(actual > 0, min_(actual, pmv), pmv)
    return where(couple & (applies | applies[partner]), couple_ism, ism)
