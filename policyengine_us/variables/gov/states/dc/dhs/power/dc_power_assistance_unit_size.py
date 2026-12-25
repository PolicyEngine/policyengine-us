from policyengine_us.model_api import *


class dc_power_assistance_unit_size(Variable):
    value_type = int
    entity = SPMUnit
    label = "DC POWER assistance unit size"
    definition_period = MONTH
    defined_for = StateCode.DC
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.72#(d)(3)",
    )

    def formula(spm_unit, period, parameters):
        return spm_unit("dc_tanf_assistance_unit_size", period)

    def formula_1999_04_01(spm_unit, period, parameters):
        excluded = unemployment_exclusions(spm_unit.members, period)
        return spm_unit("dc_tanf_assistance_unit_size", period) - spm_unit.sum(excluded)


def unemployment_exclusions(person, period):
    # TANF already excludes SSI recipients and GAC children.
    return (
        person("dc_power_unemployment_received", period)
        & ~person("dc_tanf_receives_ssi", period)
        & ~person("dc_gac_eligible_child", period)
    )
