from policyengine_us.model_api import *
from policyengine_us.tools.railroad_benefits import railroad_lump_sums


class ak_ccap_countable_railroad_lump_sums(Variable):
    value_type = float
    entity = Person
    label = "Railroad lump sums counted by the Alaska Child Care Assistance Program"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.AK
    reference = "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=242"

    def formula(person, period, parameters):
        # Manual 4080-3 C(2)(f) counts "Non-recurring lump sums in excess of
        # $500.00" and prorates "The amount over $500.00". The two inputs hold
        # different payments, so each has its own exemption.
        p = parameters(period).gov.states.ak.dpa.ccap.income.countable_income
        retroactive, other = railroad_lump_sums(person, period)
        return max_(retroactive - p.lump_sum_exemption, 0) + max_(
            other - p.lump_sum_exemption, 0
        )
