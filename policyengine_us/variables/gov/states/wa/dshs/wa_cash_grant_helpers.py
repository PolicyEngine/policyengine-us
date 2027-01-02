from policyengine_core.periods import instant

from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.benefit.wa_tanf_assistance_unit_size import (
    get_wa_income_left_out,
    get_wa_ssi_income_deduction,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.eligibility.wa_tanf_income_eligible import (
    _after_earned_income_disregards,
    _monthly_exact_f64,
    _person_gross_earned_f64,
    _person_unearned_f64,
    get_wa_loss_keeps_grant,
    get_wa_missing_deduction,
    get_wa_support_and_care_deduction,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_countable_earned_income import (
    get_wa_countable_earned_income,
)
from policyengine_us.variables.gov.states.wa.dshs.tanf.wa_tanf_countable_resources import (
    get_wa_savings_left_out_for_ssi,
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
    left_out = get_wa_income_left_out(person, period, parameters)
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


def _get_grant_for_everybody(spm_unit, period, parameters):
    """The grant if everybody, all income and all savings count.

    It is what the family had before the wages of students of 19 and 20, and the
    income and savings of people on SSI, were left out.
    """
    person = spm_unit.members
    exempt = person("wa_tanf_student_earnings_exempt", period) & ~person(
        "wa_sfa_student_pathway_eligible", period
    )
    earnings = _person_gross_earned_f64(person, period, parameters, keep_losses=True)
    gross_earned = spm_unit.sum(where(exempt, 0, max_(earnings, 0)))
    income = _after_earned_income_disregards(
        gross_earned, period, parameters
    ) + spm_unit.sum(_person_unearned_f64(person, period, parameters))
    # The standard for the unit and what comes off for SSI make up the standard for
    # everybody.
    payment_standard = spm_unit("wa_tanf_payment_standard", period).astype(np.float64)
    payment_standard = payment_standard + get_wa_ssi_income_deduction(
        spm_unit, period, parameters
    )
    grant = max_(payment_standard - income, 0)
    year = period.this_year
    # The gross limits start in January 2015.
    if period.start >= instant("2015-01-01"):
        p = parameters(period).gov.states.wa.dshs.tanf
        size = min_(spm_unit("spm_unit_size", year), p.maximum_family_size)
        grant = where(gross_earned < p.income.limit[size], grant, 0)
    savings = get_wa_savings_left_out_for_ssi(spm_unit, period, parameters)
    if np.any(savings > 0):
        all_savings = spm_unit("wa_tanf_countable_resources", period) + min_(
            savings, spm_unit("spm_unit_cash_assets", year)
        )
        limit = parameters(period).gov.states.wa.dshs.tanf.resource_limit
        # Compare whole cents, because one of the two amounts is in single precision.
        grant = where(np.round(all_savings, 2) <= limit, grant, 0)
    return grant


def get_wa_tanf_or_rca_grant(spm_unit, period, parameters, countable_income):
    """The issued grant, or the exact one while a deduction is missing.

    Dropping cents and amounts below $10 is right only if nothing more comes off
    the income. SFA dropped them before TANF and RCA did, so it always does.

    A grant below $10 is nothing if even the whole missing deduction can't bring
    it to $10. If it can, the entries leave open whether the deduction is due:
    care costs come off only before approval. Then the family keeps the grant
    that it had before support paid came off. It doesn't get more than it had when
    a student's wages and the income of somebody on SSI still counted. If it had
    nothing then, it still gets nothing.

    A family that keeps its earlier grant next to a business loss keeps cents too.
    """
    grant = get_wa_unrounded_grant(spm_unit, period, countable_income)
    issued = get_wa_issued_grant(spm_unit, period, parameters, countable_income)
    is_missing, missing, from_support = get_wa_missing_deduction(
        spm_unit, period, parameters
    )
    # A complete approval-month deduction leaves no care uncertainty.
    # Keep the separate safeguard for losses and unresolved membership.
    keeps_grant = get_wa_loss_keeps_grant(spm_unit, period, parameters)
    if not np.any(is_missing):
        return where(keeps_grant, grant, issued)
    most = get_wa_issued_grant(spm_unit, period, parameters, countable_income - missing)
    below_minimum = where(most > 0, max_(grant - from_support, 0), 0)
    # The lists of income sources start in July 2010. Before that everything counts.
    if period.start >= instant("2010-07-01") and np.any(
        is_missing & (issued == 0) & (below_minimum > 0)
    ):
        below_minimum = min_(
            below_minimum, _get_grant_for_everybody(spm_unit, period, parameters)
        )
    return select(
        [keeps_grant, ~is_missing, issued > 0],
        [grant, issued, grant],
        default=below_minimum,
    )
