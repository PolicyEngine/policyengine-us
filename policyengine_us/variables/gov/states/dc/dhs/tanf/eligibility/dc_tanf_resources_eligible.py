from policyengine_us.model_api import *


def meets_dc_resource_limit(spm_unit, period, parameters, members, resources):
    """Test an assistance unit's resources against SNAP's limit for its members."""
    usda = parameters(period).gov.usda
    limit = usda.snap.asset_test.limit
    person = spm_unit.members
    elderly_or_disabled = (
        person("age_in_month", period) >= usda.elderly_age_threshold
    ) | person("is_disabled", period)
    resource_limit = where(
        spm_unit.any(members & elderly_or_disabled),
        limit.elderly_disabled,
        limit.standard,
    )
    # Float32 sums can differ from the whole-cent total.
    return np.round(resources.astype(np.float64), 2) <= resource_limit


class dc_tanf_resources_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for DC Temporary Assistance for Needy Families (TANF) due to resources"
    definition_period = MONTH
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-217.05#(a)(2)",
        "https://www.ecfr.gov/current/title-7/subtitle-B/chapter-II/subchapter-C/part-273/subpart-D/section-273.8#p-273.8(b)",
    )
    defined_for = StateCode.DC

    def formula(spm_unit, period, parameters):
        # Children who get only General Assistance for Children are not in the
        # TANF unit.
        members = ~spm_unit.members("dc_gac_eligible_child", period)
        resources = spm_unit("dc_tanf_countable_resources", period)
        return meets_dc_resource_limit(spm_unit, period, parameters, members, resources)
