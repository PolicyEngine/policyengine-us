from policyengine_us.model_api import *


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
    # Read in January or later, the rate is the one effective that December.
    if not np.any(uses_prior_guideline):
        return 0
    rate = parameters(period).gov.ssa.cola_history.rate
    benefit = person("social_security", period)
    return where(uses_prior_guideline, benefit * rate / (1 + rate), 0)
