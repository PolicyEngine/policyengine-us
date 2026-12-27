from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.usda.wic.wic_income_limit import (
    wic_economic_unit_size,
)


class wic_fpg(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    documentation = "Federal poverty guideline for WIC, with family size incremented by the number of embryos or fetuses for pregnant applicants"
    label = "Pregnancy-adjusted poverty line for WIC"
    reference = [
        "https://www.law.cornell.edu/uscode/text/42/1786#d_2_D",
        "https://www.law.cornell.edu/cfr/text/7/246.7#d_2_vii",
    ]
    unit = USD

    def formula(spm_unit, period, parameters):
        current_pregnancies = spm_unit.sum(
            spm_unit.members("current_pregnancies", period.this_year)
        )
        # The system divides annual variables by 12 automatically when bringing them down to a month.
        # The normal FPG is an annual variable, so the system divides it by 12 by default.
        normal_fpg = spm_unit("spm_unit_fpg", period)
        state_group = spm_unit.household("state_group_str", period)
        additional = parameters(period).gov.hhs.fpg.additional_person[state_group]
        annual_pregnant_addition = additional * current_pregnancies
        # The additional amount is based on a yearly parameter, so we need to manually divide it by 12.
        monthly_pregnant_addition = annual_pregnant_addition / MONTHS_IN_YEAR
        result = normal_fpg + monthly_pregnant_addition
        has_foster_child = spm_unit.any(spm_unit.members("ga_wic_foster_child", period))
        if np.any(has_foster_child):
            size = wic_economic_unit_size(spm_unit, period)
            economic_unit_fpg = (
                fpg(size, state_group, period, parameters) / MONTHS_IN_YEAR
            )
            return where(has_foster_child, economic_unit_fpg, result)
        return result
