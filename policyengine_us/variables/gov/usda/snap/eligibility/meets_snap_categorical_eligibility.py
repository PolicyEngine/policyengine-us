from policyengine_us.model_api import *


class meets_snap_categorical_eligibility(Variable):
    value_type = bool
    entity = SPMUnit
    label = "SNAP categorical eligibility"
    documentation = "Whether this SPM unit is eligible for SNAP benefits via participation in other programs"
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2019-title7/html/USCODE-2019-title7-chap51-sec2014.htm",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(iv)",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov
        programs = p.usda.snap.categorical_eligibility
        pa_tanf_authorized = False
        if "tanf" in programs and not p.hhs.tanf.abolish_tanf:
            # An open TANF case can confer eligibility below the payment floor.
            pa_tanf_authorized = spm_unit("is_tanf_enrolled", period) & spm_unit(
                "pa_tanf_eligible", period
            )
        spm_level_programs = [program for program in programs if program != "ssi"]
        person = spm_unit.members
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        all_members_receive_ssi = spm_unit.all(receives_ssi)
        return (
            all_members_receive_ssi
            | (add(spm_unit, period, spm_level_programs) > 0)
            | spm_unit("receives_tanf", period)
            | pa_tanf_authorized
        )
