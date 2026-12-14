from policyengine_us.model_api import *


class meets_snap_categorical_eligibility(Variable):
    value_type = bool
    entity = SPMUnit
    label = "SNAP categorical eligibility"
    documentation = "Whether this SPM unit is eligible for SNAP benefits via participation in other programs"
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2019-title7/html/USCODE-2019-title7-chap51-sec2014.htm",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(vii)(C)",
    )

    def formula(spm_unit, period, parameters):
        programs = parameters(period).gov.usda.snap.categorical_eligibility
        spm_level_programs = [program for program in programs if program != "ssi"]
        person = spm_unit.members
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        all_members_receive_ssi = spm_unit.all(receives_ssi)
        receives_qualifying_benefit = (
            all_members_receive_ssi
            | (add(spm_unit, period, spm_level_programs) > 0)
            | spm_unit("receives_tanf", period)
        )
        # 7 CFR 273.2(j)(2)(vii)(C): no household is categorically eligible when
        # its head is disqualified for failing the 7 CFR 273.7 work requirements.
        # is_household_head stands in for the SNAP head of household; when no head
        # is reported the rule does not apply.
        sanctioned_head = person("is_household_head", period) & ~person(
            "meets_snap_general_work_requirements", period
        )
        return receives_qualifying_benefit & ~spm_unit.any(sanctioned_head)
