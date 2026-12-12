from policyengine_us.model_api import *


class meets_wic_income_test(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    documentation = "Meets income test for the Special Supplemental Nutrition Program for Women, Infants and Children (WIC)"
    label = "Meets WIC income test"
    reference = "https://www.law.cornell.edu/uscode/text/42/1786#d_2_A_i"

    def formula(spm_unit, period, parameters):
        income = spm_unit("wic_countable_income", period.this_year)
        person = spm_unit.members
        foster_child = person("ga_wic_foster_child", period)
        if np.any(foster_child):
            # The annual SPM-unit total includes foster children's earnings
            # and benefits. Remove their own income only in placement months.
            sources = parameters(period).gov.usda.wic.income.sources
            personal_sources = [
                source
                for source in sources
                if person.entity.get_variable(source).entity.is_person
            ]
            child_income = add(person, period.this_year, personal_sources) + max_(
                0, person("capital_gains", period.this_year)
            )
            income = income - spm_unit.sum(foster_child * child_income)
        limit = spm_unit("wic_income_limit", period.first_month)
        return income <= limit
