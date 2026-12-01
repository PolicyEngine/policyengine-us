from policyengine_us.model_api import *


def _al_ssp_grandfathered_amount(person, period, amount):
    countable_income = person("ssi_countable_income_monthly", period)
    federal_rate = person("ssi_amount_if_eligible", period)
    excess_income = max_(countable_income - federal_rate, 0)
    return max_(amount - excess_income, 0)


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
        amount = al_ssp.formula(person, period, parameters)
        grandfathered = person("al_ssp_grandfathered", period)
        return where(
            grandfathered,
            _al_ssp_grandfathered_amount(person, period, amount),
            amount,
        )
