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

        category = spm_unit("il_ccap_protective_care_category", period)
        groups = category.possible_values
        protective = (
            (category == groups.INTACT)
            | (category == groups.DEPLOYED)
            | ((category == groups.YOUTH) & p.youth_waiver)
            | ((category == groups.EXTENDED) & p.extended_waiver)
        )

        assets = spm_unit("il_ccap_family_assets", period)
        limit = parameters(period).gov.hhs.ccdf.asset_limit
        assets_eligible = where(
            p.asset_limit_applies,
            (assets <= limit) | spm_unit("il_ccap_asset_waiver", period),
            True,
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
        ordinary = income_eligible & assets_eligible & activity_eligible
        return has_eligible_child & (protective | ordinary)
