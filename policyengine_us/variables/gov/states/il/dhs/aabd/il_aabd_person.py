from policyengine_us.model_api import *


class il_aabd_person(Variable):
    value_type = float
    entity = Person
    label = "Illinois Aid to the Aged, Blind or Disabled (AABD) cash benefit per person"
    unit = USD
    definition_period = MONTH
    defined_for = "il_aabd_eligible_person"
    reference = "https://www.dhs.state.il.us/page.aspx?item=15965"

    def formula(person, period, parameters):
        total_needs = person("il_aabd_need_standard_person", period)
        budgeted_income = person("il_aabd_budgeted_income", period)
        shortfall = total_needs - budgeted_income
        minimum = parameters(period).gov.states.il.dhs.aabd.payment.minimum_payment
        # Compare cents to allow an exact minimum despite floating-point error.
        meets_minimum = np.round(shortfall, 2) >= minimum
        return where(meets_minimum, max_(shortfall, minimum), 0)
