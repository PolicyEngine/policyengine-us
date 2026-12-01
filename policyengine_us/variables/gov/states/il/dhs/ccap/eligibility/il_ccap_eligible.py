from policyengine_us.model_api import *


class il_ccap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Illinois Child Care Assistance Program (CCAP)"
    definition_period = MONTH
    defined_for = StateCode.IL
    reference = (
        "https://www.dhs.state.il.us/page.aspx?item=104995",
        "https://www.ecfr.gov/current/title-45/section-98.20#p-98.20(a)(2)(ii)",
        # PDF pages 24-25, section 2.2.6.
        "https://idec.illinois.gov/content/dam/soi/en/web/idec/documents/policies/ACF-118%20CCDF%20FFY%202025-2027%20For%20Illinois%20Amend%202.pdf#page=24",
        "https://www.dhs.state.il.us/page.aspx?item=145161",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.il.dhs.ccap.eligibility
        income_eligible = spm_unit("il_ccap_income_eligible", period)
        has_eligible_child = add(spm_unit, period, ["il_ccap_eligible_child"]) > 0

        meets_asset_limit = spm_unit("is_ccdf_asset_eligible", period.this_year)
        asset_limit_waived = spm_unit("il_ccap_protective_care_override", period)
        assets_eligible = where(
            p.asset_limit_applies, meets_asset_limit | asset_limit_waived, True
        )

        parent_meets_working_requirements = spm_unit(
            "il_ccap_parent_meets_working_requirements", period
        )
        is_homeless = spm_unit.household("is_homeless", period.this_year)
        # Annual homelessness status is used for each month because application
        # and documentation dates are unavailable.
        activity_eligible = parent_meets_working_requirements | (
            p.homeless_activity_exemption & is_homeless
        )
        return (
            income_eligible & has_eligible_child & assets_eligible & activity_eligible
        )
