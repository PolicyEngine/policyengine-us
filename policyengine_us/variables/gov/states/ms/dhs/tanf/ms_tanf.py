from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ms.dhs.tanf._storage_error import (
    drop_cents,
)


def share_of_unmet_need(spm_unit, period, p):
    """60% of the need standard less net income, in whole dollars."""
    need = spm_unit("ms_tanf_need_standard", period).astype(np.float64)
    countable_income = spm_unit("ms_tanf_countable_income", period)
    unmet_need = max_(need - countable_income, 0)
    return drop_cents(unmet_need * p.unmet_need_rate, need)


class ms_tanf(Variable):
    value_type = float
    entity = SPMUnit
    label = "Mississippi TANF"
    unit = USD
    definition_period = MONTH
    defined_for = "ms_tanf_eligible"
    reference = (
        # PDF pages 459, 888
        "https://www.mdhs.ms.gov/wp-content/uploads/2019/07/TANF-Manual-Revised_7.19.pdf#page=459",
        # PDF pages 459, 970
        "https://www.sos.ms.gov/adminsearch/ACCode/00000330c.pdf#page=459",
        "https://www.mdhs.ms.gov/post/historic-tanf-increase-delivered-to-mississippi-tanf-recipients-beginning-today/",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ms.dhs.tanf
        benefit = min_(
            share_of_unmet_need(spm_unit, period, p),
            spm_unit("ms_tanf_maximum_benefit", period),
        )
        return where(benefit >= p.minimum_payment, benefit, 0)

    def formula_2021_04_01(spm_unit, period, parameters):
        # MDHS raised the grant of families "who received the maximum amount" of
        # the older schedule to the new maximum. It gave no rule for other
        # families, so they keep the ordinary calculation until the revised need
        # table takes effect in December 2024.
        p = parameters(period).gov.states.ms.dhs.tanf
        maximum = spm_unit("ms_tanf_maximum_benefit", period)
        older = parameters("2021-03-01").gov.states.ms.dhs.tanf.payment_standard
        increase = p.payment_standard.first_person - older.first_person
        benefit = share_of_unmet_need(spm_unit, period, p)
        had_older_maximum = benefit >= maximum - increase
        ordinary = where(benefit >= p.minimum_payment, benefit, 0)
        return where(had_older_maximum, maximum, ordinary)

    formula_2024_12_01 = formula
