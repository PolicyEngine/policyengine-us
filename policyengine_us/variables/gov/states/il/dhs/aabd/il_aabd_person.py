from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.il.dhs.aabd.eligibility.il_aabd_financial_eligible_person import (
    _meets_payment_minimum,
)


class il_aabd_person(Variable):
    value_type = float
    entity = Person
    label = "Illinois Aid to the Aged, Blind or Disabled (AABD) cash benefit per person"
    unit = USD
    definition_period = MONTH
    defined_for = "il_aabd_eligible_person"

    def formula(person, period, parameters):
        total_needs = person("il_aabd_need_standard_person", period)
        budgeted_income = person("il_aabd_budgeted_income", period)
        shortfall = total_needs.astype(np.float64) - budgeted_income
        own_income = person("il_aabd_countable_income", period)
        diversion = budgeted_income > own_income
        payable = _meets_payment_minimum(
            person, period, parameters, total_needs, shortfall, diversion
        )
        amount = where(diversion, round_(shortfall, 2), shortfall)
        return where(payable, amount, 0)
