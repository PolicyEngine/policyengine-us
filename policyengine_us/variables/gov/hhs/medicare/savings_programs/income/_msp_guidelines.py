from policyengine_us.model_api import *


def msp_guidelines(person, period, parameters):
    state_group = person.household("state_group_str", period)
    p = parameters(period).gov.hhs.fpg
    individual = p.first_person[state_group]
    additional = p.additional_person[state_group]
    ma = parameters(period).gov.states.ma.hhs.msp
    if period.start.month < ma.fpg_update_month:
        is_ma = person.household("state_code", period) == StateCode.MA
        previous = parameters(period.last_year).gov.hhs.fpg
        individual = where(is_ma, previous.first_person.CONTIGUOUS_US, individual)
        additional = where(is_ma, previous.additional_person.CONTIGUOUS_US, additional)
    return individual, individual + additional
