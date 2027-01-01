from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ia.dhs.fip.income._budget import (
    independent_budgets,
)
from policyengine_us.variables.gov.states.ia.dhs.fip._schedule import (
    whole_dollar_grant,
)


class ia_fip(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa Family Investment Program (FIP)"
    unit = USD
    definition_period = MONTH
    defined_for = "ia_fip_eligible"
    reference = (
        "https://hhs.iowa.gov/media/3968/download#page=58",
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=20",
        "https://www.legis.iowa.gov/docs/iac/chapter/11-25-2026.441.45.pdf#page=2",
        "https://www.legis.iowa.gov/docs/publications/IACS/802504.pdf#page=207",
    )

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("ia_fip_payment_standard", period)
        countable_income = spm_unit("ia_fip_countable_income", period)
        benefit = max_(payment_standard - countable_income, 0)
        return min_(benefit, payment_standard)

    def formula_1993_10_01(spm_unit, period, parameters):
        payment_standard = spm_unit("ia_fip_payment_standard", period)
        countable_income = spm_unit("ia_fip_countable_income", period)
        p = parameters(period).gov.states.ia.dhs.fip
        grant = whole_dollar_grant(
            payment_standard, countable_income, p.minimum_payment
        )
        groups = independent_budgets(spm_unit, period, p)
        if groups is None:
            return grant
        return groups.total(spm_unit, groups.grant, grant)
