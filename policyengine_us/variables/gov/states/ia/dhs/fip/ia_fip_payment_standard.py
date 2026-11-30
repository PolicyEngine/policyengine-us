from policyengine_us.model_api import *


class ia_fip_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa FIP payment standard"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31"
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip
        people = spm_unit("ia_fip_eligible_group_size", period)
        capped_people = max_(1, min_(people, p.max_unit_size)).astype(int)
        additional_people = max_(people - capped_people, 0)

        base = p.payment_standard.main[capped_people]
        additional_amount = p.payment_standard.additional * additional_people
        return where(people > 0, base + additional_amount, 0)
