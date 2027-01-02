from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import fip_standard
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    independent_budgets,
)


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
        standard = fip_standard(people, p.max_unit_size, p.payment_standard)
        groups = independent_budgets(spm_unit, period, p)
        if groups is None:
            return standard
        return groups.total(spm_unit, groups.payment, standard)
