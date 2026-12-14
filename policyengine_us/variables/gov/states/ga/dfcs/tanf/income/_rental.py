from policyengine_us.model_api import *


def active_rental_income(person, period, parameters):
    p = parameters(period).gov.states.ga.dfcs.tanf.income.sources
    hours = person("ga_tanf_rental_management_hours", period)
    return where(
        hours >= p.active_rental_management_hours, person("rental_income", period), 0
    )
