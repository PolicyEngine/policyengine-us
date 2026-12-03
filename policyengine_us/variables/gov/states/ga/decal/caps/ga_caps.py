from policyengine_us.model_api import *


class ga_caps(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Georgia CAPS benefit amount"
    definition_period = MONTH
    defined_for = "ga_caps_eligible"
    reference = "https://caps.decal.ga.gov/assets/downloads/CAPS/0-CAPS_Policy-Manual.pdf#page=55"

    def formula(spm_unit, period, parameters):
        person = spm_unit.members

        max_weekly = person("ga_caps_maximum_weekly_benefit", period)
        sum_max_weekly = spm_unit.sum(max_weekly)
        sum_max_monthly = sum_max_weekly * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)

        expenses_monthly = spm_unit("spm_unit_pre_subsidy_childcare_expenses", period)
        base_monthly = min_(expenses_monthly, sum_max_monthly)

        family_fee = spm_unit("ga_caps_family_fee", period)
        # The Quality Rated add-on is paid to the provider and does not lower
        # the family's child care bill, so it is not part of this benefit.
        # See ga_caps_quality_rated_add_on.
        return max_(base_monthly - family_fee, 0)
