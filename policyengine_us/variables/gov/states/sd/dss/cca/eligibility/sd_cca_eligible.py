from policyengine_us.model_api import *


class sd_cca_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "South Dakota CCA eligible"
    definition_period = MONTH
    defined_for = StateCode.SD
    reference = (
        "https://dss.sd.gov/docs/childcare/assistance/BEES_CCA_Policy_Manual.pdf#page=37",
        "https://www.ecfr.gov/current/title-45/subtitle-A/subchapter-A/part-98/subpart-C/section-98.20#p-98.20(a)(3)(ii)(A)",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.sd.dss.cca.eligibility
        person = spm_unit.members
        eligible_child = person("sd_cca_eligible_child", period)
        has_eligible_child = spm_unit.any(eligible_child)
        income_eligible = spm_unit("sd_cca_income_eligible", period)
        asset_eligible = spm_unit("is_ccdf_asset_eligible", period)
        protective_services = person(
            "receives_or_needs_protective_services", period.this_year
        )
        # An eligible child in protective services exempts the whole family
        # from the asset limit, including siblings in ordinary care.
        asset_exempt = p.protective_services_asset_exemption & spm_unit.any(
            eligible_child & protective_services
        )
        return has_eligible_child & income_eligible & (asset_eligible | asset_exempt)
