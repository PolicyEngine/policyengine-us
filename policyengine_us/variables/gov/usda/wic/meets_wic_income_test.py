from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.wic._countable_income import wic_income_parts


class meets_wic_income_test(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    documentation = "Meets income test for the Special Supplemental Nutrition Program for Women, Infants and Children (WIC)"
    label = "Meets WIC income test"
    reference = "https://www.law.cornell.edu/uscode/text/42/1786#d_2_A_i"

    def formula(spm_unit, period, parameters):
        income = spm_unit("wic_countable_income", period.this_year)
        foster_child = spm_unit.members("ga_wic_foster_child", period)
        if np.any(foster_child):
            # The annual SPM-unit total includes foster children's earnings
            # and benefits. Remove their own income only in placement months.
            personal, _ = wic_income_parts(spm_unit, period.this_year, parameters)
            income = income - spm_unit.sum(foster_child * personal)
        limit = spm_unit("wic_income_limit", period.first_month)
        return income <= limit
