from policyengine_us.model_api import *


class ma_tafdc_applicable_income_grant_amount(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) countable income"
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-210",
        "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236",
    )
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        # Per 106 CMR 704.236, the earned income of a teen parent's parents and
        # their other dependents is not counted in the months the teen parent
        # has their own assistance unit.
        person = spm_unit.members
        in_unit = ~person("ma_tafdc_excluded_from_teen_parent_unit", period)
        earned = spm_unit.sum(
            person("ma_tafdc_countable_earned_income", period) * in_unit
        )
        return earned + spm_unit("ma_tafdc_countable_unearned_income", period)
