from policyengine_us.model_api import *


def assisted_children(spm_unit, period):
    # R6-5-4912(B)(9)(a) and R6-5-4914(A)(3): the foster child qualifies
    # even when the parent's application for their own children fails.
    person = spm_unit.members
    eligible_child = person("az_ccap_eligible_child", period)
    foster = person("is_in_foster_care", period)
    income_eligible = spm_unit("az_ccap_income_eligible", period)
    categorical = spm_unit("az_ccap_categorically_eligible", period)
    activity = spm_unit("az_ccap_activity_eligible", period)
    family_eligible = (income_eligible | categorical) & activity
    return eligible_child & (foster | spm_unit.project(family_eligible))


class az_ccap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Arizona Child Care Assistance Program"
    definition_period = MONTH
    defined_for = StateCode.AZ
    reference = (
        "https://des.az.gov/services/child-and-family/child-care/how-apply-for-child-care-assistance",
        # R6-5-4912(B)(9)(a)
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=28",
        # R6-5-4914(A) Child Care Assistance Without Regard to Income
        "https://apps.azsos.gov/public_services/Title_06/6-05.pdf#page=29",
    )

    def formula(spm_unit, period, parameters):
        asset_eligible = spm_unit("is_ccdf_asset_eligible", period.this_year)
        return asset_eligible & spm_unit.any(assisted_children(spm_unit, period))
