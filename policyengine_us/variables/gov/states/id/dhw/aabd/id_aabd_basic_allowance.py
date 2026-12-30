from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.id.dhw.aabd.id_aabd_living_arrangement import (
    IDAAbdLivingArrangement,
)


class id_aabd_basic_allowance(Variable):
    value_type = float
    entity = Person
    label = "Idaho AABD monthly basic allowance before allocation between spouses"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ID
    reference = "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=39"

    def formula(person, period, parameters):
        arrangement = person("id_aabd_living_arrangement", period)
        p = parameters(period).gov.states.id.dhw.aabd.payment
        rates = parameters(period).gov.ssa.ssi.amount
        LA = IDAAbdLivingArrangement

        # Section 501 ties only these allowances to dollar changes in SSI.
        couple_rate = (arrangement == LA.COUPLE) | (arrangement == LA.ESSENTIAL_PERSON)
        federal_rate = select(
            [arrangement == LA.SINGLE, couple_rate],
            [rates.individual, rates.couple],
            default=0,
        )
        return federal_rate + p.basic_allowance[arrangement]
