import numpy as np

from policyengine_us.model_api import *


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
        maximum_benefit = spm_unit("ms_tanf_maximum_benefit", period)
        countable_income = spm_unit("ms_tanf_countable_income", period)
        need = spm_unit("ms_tanf_need_standard", period)
        unmet_need = max_(need - countable_income, 0)
        benefit = min_(np.floor(unmet_need * p.unmet_need_rate), maximum_benefit)
        return where(benefit >= p.minimum_payment, benefit, 0)

    def formula_2021_04_01(spm_unit, period, parameters):
        deficit_benefit = ms_tanf.formula(spm_unit, period, parameters)
        maximum_benefit = spm_unit("ms_tanf_maximum_benefit", period)
        countable_income = spm_unit("ms_tanf_countable_income", period)
        # The April increase raised full grants. Use the full grant for cases
        # with no countable income until the revised need table takes effect.
        return where(countable_income == 0, maximum_benefit, deficit_benefit)

    formula_2024_12_01 = formula
