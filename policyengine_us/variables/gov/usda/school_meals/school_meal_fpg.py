from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.aca_fpg import (
    CONTIGUOUS_STATE_GROUP,
    STATE_GROUPS_WITHOUT_GUIDELINE,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class school_meal_fpg(Variable):
    value_type = float
    entity = SPMUnit
    label = "School meal federal poverty guideline"
    definition_period = YEAR
    unit = USD
    documentation = (
        "Poverty guideline behind the school meal income eligibility "
        "guidelines. USDA applies the guideline for the 48 contiguous states "
        "and the District of Columbia to Guam and the territories, for which "
        "HHS defines no guideline; Alaska and Hawaii keep their own."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1758#b_1_A",
        "https://www.govinfo.gov/content/pkg/FR-2026-04-09/pdf/2026-06842.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        guideline = spm_unit("spm_unit_fpg", period)
        state_group = spm_unit.household("state_group_str", period)
        in_territory = np.isin(state_group, STATE_GROUPS_WITHOUT_GUIDELINE)
        size = spm_unit("spm_unit_size", period)
        contiguous_guideline = fpg(size, CONTIGUOUS_STATE_GROUP, period, parameters)
        return where(in_territory, contiguous_guideline, guideline)
