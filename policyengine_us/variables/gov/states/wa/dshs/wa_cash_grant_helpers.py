from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_ssi_income_left_out,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    _monthly_exact_f64,
    get_wa_missing_deduction,
    get_wa_support_and_care_deduction,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_countable_earned_income import (
    get_wa_countable_earned_income,
)


def get_wa_countable_income(
    spm_unit, period, parameters, countable_income, earnings_exempt
):
    """A program's countable income in double precision, at least zero.

    The variable named by countable_income is stored in single precision, like
    each income it adds up. Three incomes can put it $0.0001 too high, enough to
    turn an exact $10 grant into $9.9999. So add up the yearly amounts again.
    """
    simulation = spm_unit.simulation
    stored = spm_unit(countable_income, period).astype(np.float64)
    # The lists of income sources start in July 2010. Before that the family's or
    # each person's total is entered.
    if period.start < instant("2010-07-01") or any(
        has_input_for_period(simulation, name, period)
        for name in (countable_income, "wa_tanf_countable_income")
    ):
        return max_(stored, 0)
    person = spm_unit.members
    exact = get_wa_countable_earned_income(
        spm_unit, period, parameters, person(earnings_exempt, period)
    )
    left_out = get_wa_ssi_income_left_out(person, period, parameters)
    for source in parameters(period).gov.hhs.tanf.cash.income.sources.unearned:
        amount = _monthly_exact_f64(person, source, period)
        exact = exact + spm_unit.sum(where(left_out, 0, amount))
    exact = exact - get_wa_support_and_care_deduction(spm_unit, period, parameters)
    # A difference of half a cent or more means that a part of the income was
    # entered or reformed. Then the stored amount stands.
    return max_(where(np.abs(exact - stored) < 0.005, exact, stored), 0)


def get_wa_unrounded_grant(spm_unit, period, countable_income):
    """The payment standard less countable income (WAC 388-450-0162(3)(c))."""
    payment_standard = spm_unit("wa_tanf_payment_standard", period)
    return max_(payment_standard.astype(np.float64) - countable_income, 0)


def get_wa_issued_grant(spm_unit, period, parameters, countable_income):
    """The grant in whole dollars, or nothing if it is below the minimum.

    WAC 388-412-0005(4)-(5) covers every cash grant: TANF, SFA and RCA.
    """
    grant = get_wa_unrounded_grant(spm_unit, period, countable_income)
    # An entered countable income comes in single precision, so a grant that
    # comes to whole dollars can fall a storage step short of them. A step grows
    # with the amount: $0.00006 at $600 and $0.00012 above $1,024. Yearly
    # amounts in whole cents, spread over 12 months and halved, never come
    # closer than $0.0004 to the next whole dollar.
    storage_steps = max_(1e-4, 1.5 * np.spacing(countable_income.astype(np.float32)))
    whole_dollars = np.floor(grant + storage_steps)
    minimum_payment = parameters(period).gov.states.wa.dshs.sfa.minimum_payment
    return where(whole_dollars >= minimum_payment, whole_dollars, 0)


def get_wa_tanf_or_rca_grant(spm_unit, period, parameters, countable_income):
    """The issued grant, or the exact one while a deduction is missing.

    Dropping cents and amounts below $10 is right only if nothing more comes off
    the income. SFA dropped them before TANF and RCA did, so it always does.

    A grant below $10 is nothing if even the whole missing deduction can't bring
    it to $10. If it can, the entries leave open whether the deduction is due:
    care costs come off only before approval. Then the family keeps the grant
    that it had before support paid came off.
    """
    grant = get_wa_unrounded_grant(spm_unit, period, countable_income)
    issued = get_wa_issued_grant(spm_unit, period, parameters, countable_income)
    is_missing, missing, from_support = get_wa_missing_deduction(
        spm_unit, period, parameters
    )
    most = get_wa_issued_grant(spm_unit, period, parameters, countable_income - missing)
    below_minimum = where(most > 0, max_(grant - from_support, 0), 0)
    return where(is_missing, where(issued > 0, grant, below_minimum), issued)
