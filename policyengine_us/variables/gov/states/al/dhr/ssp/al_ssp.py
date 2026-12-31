from policyengine_us.model_api import *

from policyengine_us.variables.gov.states.al.dhr.ssp._al_ssp_award import (
    al_ssp_award,
)


class al_ssp(Variable):
    value_type = float
    entity = Person
    label = "Alabama State Supplementary Payment"
    unit = USD
    definition_period = MONTH
    defined_for = "al_ssp_eligible"
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-4#page=24",
        "https://admincode.legislature.state.al.us/api/chapter/660-2-4#page=10",
        "https://admincode.legislature.state.al.us/api/chapter/660-2-4#page=13",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=106",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.al.dhr.ssp
        payment_category = person("al_ssp_payment_category", period)
        return p.amount[payment_category]

    def formula_1995_01_01(person, period, parameters):
        category = person("al_ssp_payment_category", period)
        amount = parameters(period).gov.states.al.dhr.ssp.amount[category]
        award = al_ssp_award(person, period, parameters, category, amount)
        # Use the table for callers supplying eligibility directly.
        return where(award > 0, award, amount)
