from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_payment_deferred,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.status.ssi_federal_living_arrangement import (
    SSIFederalLivingArrangement,
)


def federal_supplement_payment(payment, parameters, period):
    """Apply SSA's rounding and minimum payment to a federally paid supplement.

    Federal administration discards digits beyond the third decimal place,
    rounds up to cents, and pays at least one dollar for a positive amount.
    Sources: POMS SI 02001.005 and SI 02001.010.
    """
    minimum = parameters(period).gov.ssa.ssi.state_supplement.minimum_payment
    rounded = np.ceil(np.floor(payment * 1_000) / 10) / 100
    return where(rounded > 0, max_(rounded, minimum), 0)


def supplement_medicaid_enrolled(person, period, candidate, state):
    """Medicaid enrollment of a state supplement's candidates, false for others.

    Pass the people for whom Medicaid enrollment decides the supplement: those
    who meet its other conditions. Once the Medicaid community engagement
    requirement applies, medicaid_enrolled_for_ssi_state_supplement calculates
    Medicaid again in a private branch for everyone in the simulation, so read
    it only when a candidate lives in the state. `state` names the variable that
    the supplement's defined_for reads, so both pick the same people.
    """
    year = period.this_year
    candidate = candidate & person.household(state, year)
    if not np.any(candidate):
        return candidate
    return candidate & person("medicaid_enrolled_for_ssi_state_supplement", year)


def ssi_state_supplement(
    person,
    period,
    parameters,
    individual_rate,
    couple_rate,
    federal_payment_rules=True,
    joint=None,
    federal_payment_timing=None,
    use_actual_ssi=False,
):
    """Apply SSI-based supplement income, couple and spouse-deeming rules.

    Rates are state supplements, excluding federal SSI. Each member supplies
    the same-category couple rate; averaging these rates implements mixed
    arrangements where the state's published schedule supports that method.
    Set federal_payment_rules only for SSA-administered payments; state
    administrators do not inherit the federal rounding or minimum payment.
    Sources: 20 CFR 416.2025; POMS SI 01320.430 D, SI 02005.030 G,
    SI 02001.005 and SI 02001.010. Callers apply state-specific eligibility.
    Pass joint only where a state's couple test differs from SSI's.
    Federal payment timing is independent of rounding and the minimum.
    By default a child whose $30 rate depends on private insurance is budgeted
    without that limit, as SSA does for the supplements it pays (POMS SI
    00520.011 F.4). Set use_actual_ssi for a state that pays its own.
    """
    if joint is None:
        joint = person("ssi_couple_computation_applies", period)
    couple_total = _ssi_couple_total(person, period.this_year, couple_rate / 2)
    standard = where(joint, couple_total / 2, individual_rate)
    if use_actual_ssi:
        countable = person("ssi_countable_income_monthly", period)
        federal_amount = person("ssi_amount_if_eligible", period)
    else:
        countable = person("ssi_countable_income_monthly_before_combined_limit", period)
        federal_amount = person("ssi_amount_if_eligible_before_combined_limit", period)
    excess = max_(countable - federal_amount, 0)
    payment = max_(standard - excess, 0)

    deeming = person("is_ssi_spousal_deeming_applies_monthly", period)
    deemed = person("ssi_income_deemed_from_ineligible_spouse_monthly", period)
    own_income = max_(countable - deemed, 0)
    ssi = parameters(period).gov.ssa.ssi
    federal_la = person("ssi_federal_living_arrangement", period)
    own_federal_amount = ssi.amount.individual * where(
        federal_la == SSIFederalLivingArrangement.ANOTHER_PERSONS_HOUSEHOLD,
        1 - ssi.amount.one_third_reduction_rate,
        1,
    )
    own_payment = max_(individual_rate - max_(own_income - own_federal_amount, 0), 0)
    # SI 01320.430 D.2: use the higher individual rate where it exceeds
    # the couple rate (including New Jersey's ineligible-spouse variation).
    deemed_payment = max_(max_(couple_rate, individual_rate) - excess, 0)
    payment = where(deeming, min_(own_payment, deemed_payment), payment)

    eligible = person("is_ssi_eligible", period) & person(
        "takes_up_ssi_if_eligible", period.this_year
    )
    # POMS SI 01415.058 A and 20 CFR 416.2015(c). These states use SSA
    # for all arrangements handled here. Other callers can opt in by category.
    if federal_payment_timing is None:
        state = person.household("state_code_str", period.this_year)
        federal_payment_timing = np.isin(state, ["CA", "MT", "NV", "NJ"])
    eligible &= np.logical_not(
        federal_payment_timing & ssi_payment_deferred(person, period, parameters)
    )
    federal_payment = federal_supplement_payment(payment, parameters, period)
    return eligible * where(federal_payment_rules, federal_payment, payment)
