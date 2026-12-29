from policyengine_us.model_api import *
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


def msp_transition_cola_exclusion(person, period, parameters, uses_prior_guideline):
    # 42 U.S.C. 1396d(p)(2)(D) leaves out of a transition month's income the
    # Social Security increase for benefits payable from December of the
    # previous year; 130 CMR 520.015(F) leaves it out until MassHealth's next
    # poverty-level adjustment. This is each person's monthly increase in the
    # months the caller flags (for Massachusetts, the months that still use
    # the prior year's guideline), and zero otherwise.
    if not np.any(uses_prior_guideline):
        return 0
    year = period.start.year
    events = cola_events(parameters, year)
    if not events or events[-1]["payment_year"] != year:
        return 0
    event = events[-1]
    rate = event["rate"]
    # Infer the pre-increase amount only for benefits exposed to this
    # event. Undated annual benefits are assumed to have been in payment.
    benefit = person("social_security", period)
    unexposed = 0
    components = 0
    missed_event = False
    for component in ("retirement", "disability", "survivors", "dependents"):
        prefix = f"social_security_{component}"
        start = person(f"{prefix}_entitlement_year", period.this_year)
        first = person(f"{prefix}_first_cola_year", period.this_year)
        month = person(f"{prefix}_first_cola_month", period.this_year)
        missed = (
            (start >= year)
            | (first > year)
            | ((first == year) & (month > event["payment_month"]))
        )
        amount = person(prefix, period)
        components = components + amount
        missed_event = missed_event | missed
        unexposed = unexposed + where(missed, amount, 0)
    # If only the aggregate amount and a start date are available, use the
    # reported date for that amount.
    exposed = where((components == 0) & missed_event, 0, max_(benefit - unexposed, 0))
    return where(uses_prior_guideline, exposed * rate / (1 + rate), 0)
