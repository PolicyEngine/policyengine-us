from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.eligibility._tanf_cash_this_month import (
    tanf_cash_this_month,
)


class meets_snap_categorical_eligibility(Variable):
    value_type = bool
    entity = SPMUnit
    label = "SNAP categorical eligibility"
    documentation = "Whether this SPM unit is eligible for SNAP benefits via participation in other programs"
    definition_period = MONTH
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2019-title7/html/USCODE-2019-title7-chap51-sec2014.htm",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.2#p-273.2(j)(2)(vii)",
    )

    def formula(spm_unit, period, parameters):
        programs = parameters(period).gov.usda.snap.categorical_eligibility
        spm_level_programs = [program for program in programs if program != "ssi"]
        person = spm_unit.members
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        all_members_receive_ssi = spm_unit.all(receives_ssi)
        # 7 CFR 273.2(j)(2)(i)(A) and (E): a household is categorically eligible
        # when "all members" receive cash assistance or SSI. TANF is modeled for
        # the whole SPM unit. Arkansas is the exception: its calculated grant counts
        # only in the months that have one, and somebody outside the TEA unit
        # receives nothing. Entered TANF counts for everybody in a month without a
        # qualifying child, because nothing shows whom it covers.
        unit_is_known = (
            spm_unit.household("state_code_str", period) == "AR"
        ) & spm_unit.any(person("ar_tea_qualifying_child", period))
        without_cash = unit_is_known & spm_unit.any(
            ~person("ar_tea_unit_member", period)
            & ~receives_ssi
            & ~person("is_snap_excluded_member", period)
        )
        receives_tanf_cash = spm_unit("receives_tanf", period) | tanf_cash_this_month(
            spm_unit, period, parameters
        )
        receives_qualifying_benefit = all_members_receive_ssi | (
            receives_tanf_cash & ~without_cash
        )
        for program in spm_level_programs:
            receives = add(spm_unit, period, [program]) > 0
            if program == "tanf":
                receives = receives & receives_tanf_cash & ~without_cash
            receives_qualifying_benefit = receives_qualifying_benefit | receives
        # 7 CFR 273.2(j)(2)(vii)(C): no household is categorically eligible
        # if "the head of the household is disqualified for failure to comply
        # with the work requirements in accordance with § 273.7". That is the
        # general work requirement, not the ABAWD time limit (§ 273.24).
        # NOTE: the head is the supplied is_household_head. For § 273.7,
        # 273.1(d)(2) makes the head the principal wage earner unless the
        # household chose an adult parent; that rule needs earnings from the
        # two months before the violation, which the model doesn't hold.
        head_disqualified = spm_unit.any(
            person("is_household_head", period)
            & ~person("meets_snap_general_work_requirements", period)
        )
        return receives_qualifying_benefit & ~head_disqualified
