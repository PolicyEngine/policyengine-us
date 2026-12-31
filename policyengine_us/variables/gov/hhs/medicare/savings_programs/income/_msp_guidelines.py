from policyengine_us.model_api import *
from policyengine_us.tools.social_security.means_test import (
    before_receipt,
    component_receipt_month,
    component_receipt_year,
)
from policyengine_us.tools.social_security_benefit_levers import cola_events


def msp_annual_amount(monthly):
    # Recover annual cents before comparing exact percentages. A monthly
    # float32 can place income at the ceiling just above or below it.
    return np.round(monthly.astype(float) * MONTHS_IN_YEAR, 2)


def msp_uses_prior_guideline(person, period, parameters):
    # MassHealth changes its income limits on March 1 from 2020, so January and
    # February compare income with the prior year's poverty guideline.
    ma = parameters(period).gov.states.ma.hhs.msp
    in_ma = person.household("state_code", period) == StateCode.MA
    return in_ma & (period.start.month < ma.fpg_update_month)


def msp_leaves_out_january_increase(person, period, parameters):
    # Washington counts the January Social Security increase from April (WAC
    # 182-517-0100(3)(d)(ii)), when its new poverty guideline takes effect.
    wa = parameters(period).gov.states.wa.hca.msp
    in_wa = person.household("state_code", period) == StateCode.WA
    return msp_uses_prior_guideline(person, period, parameters) | (
        in_wa & (period.start.month < wa.fpg_update_month)
    )


def msp_guidelines(person, period, parameters):
    state_group = person.household("state_group_str", period)
    p = parameters(period).gov.hhs.fpg
    individual = p.first_person[state_group]
    additional = p.additional_person[state_group]
    prior = msp_uses_prior_guideline(person, period, parameters)
    if np.any(prior):
        previous = parameters(period.last_year).gov.hhs.fpg
        individual = where(prior, previous.first_person.CONTIGUOUS_US, individual)
        additional = where(prior, previous.additional_person.CONTIGUOUS_US, additional)
    return individual, individual + additional


def ma_msp_annual_limit(annual_fpg, rate):
    # 130 CMR 520.009(B) applies the rate to the unrounded monthly FPL
    # and rounds the resulting standard up to a whole dollar. Convert
    # back to annual dollars for the income and spouse comparisons.
    monthly = annual_fpg.astype(float) / MONTHS_IN_YEAR * rate
    return np.ceil(np.round(monthly, 8)) * MONTHS_IN_YEAR


def msp_social_security_adjustment(person, period, parameters, exclude_cola):
    """Difference between this month's checks and the annual average."""
    benefit = person("social_security", period)
    if not np.any(benefit):
        return 0
    year = period.start.year
    # 42 U.S.C. 1396d(p)(2)(D) and 130 CMR 520.015(F) leave the January
    # increase out of the budget while the prior guideline applies.
    events = cola_events(parameters, year) if np.any(exclude_cola) else []
    event = events[-1] if events and events[-1]["payment_year"] == year else None
    continuing = where(exclude_cola, 1 / (1 + event["rate"]), 1) if event else 1

    total = 0
    counted = 0
    dated_components = 0
    aggregate_factor = continuing
    for component in ("retirement", "disability", "survivors", "dependents"):
        prefix = f"social_security_{component}"
        receipt_year = component_receipt_year(person, period.this_year, component)
        receipt_month = component_receipt_month(person, period.this_year, component)
        # Title II checks follow entitlement by a month. Spread the
        # reported annual amount over the months with a check this year.
        starts_this_year = receipt_year == year
        months = MONTHS_IN_YEAR - where(starts_this_year, receipt_month - 1, 0)
        started = (receipt_year < year) | (
            starts_this_year & (period.start.month >= receipt_month)
        )
        factor = where(started, MONTHS_IN_YEAR / months, 0)
        dated = receipt_year > 0
        if event:
            first_year = person(f"{prefix}_first_cola_year", period.this_year)
            first_month = person(f"{prefix}_first_cola_month", period.this_year)
            missed = (
                before_receipt(year, receipt_year, receipt_month)
                | (first_year > year)
                | ((first_year == year) & (first_month > event["payment_month"]))
            )
            factor = where(missed, factor, factor * continuing)
            dated = dated | (first_year > 0)
        amount = person(prefix, period.this_year)
        total = total + amount
        counted = counted + amount * factor
        dated_components = dated_components + dated.astype(int)
        aggregate_factor = where(dated, factor, aggregate_factor)

    # Preserve an explicit total. Use the component amounts as weights,
    # or the sole reported date if only an aggregate benefit was given.
    fallback = where(dated_components == 1, aggregate_factor, continuing)
    factor = where(total > 0, counted / where(total > 0, total, 1), fallback)
    return benefit * (factor - 1)
