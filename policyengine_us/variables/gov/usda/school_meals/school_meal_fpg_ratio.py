from policyengine_us.model_api import *


class school_meal_fpg_ratio(Variable):
    value_type = float
    label = "School meal FPG ratio"
    entity = SPMUnit
    definition_period = YEAR
    documentation = (
        "SPM unit's countable income as a share of the school meal poverty guideline."
    )
    unit = "/1"

    def formula(spm_unit, period, parameters):
        income = spm_unit("school_meal_countable_income", period)
        return income / spm_unit("school_meal_fpg", period)
