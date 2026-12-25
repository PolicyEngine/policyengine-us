from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import fip_standard


class ia_fip_standard_of_need(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa FIP standard of need"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=31"
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ia.dhs.fip
        people = spm_unit("ia_fip_eligible_group_size", period)
        return fip_standard(people, p.max_unit_size, p.need_standard)
