from policyengine_us.model_api import *
from policyengine_core.periods import period as period_
from policyengine_us.variables.gov.usda.snap.eligibility.meets_snap_categorical_eligibility import (
    meets_snap_categorical_eligibility as baseline_categorical_eligibility,
)


def create_abolish_snap_bbce() -> Reform:
    class meets_snap_categorical_eligibility(Variable):
        value_type = bool
        entity = SPMUnit
        label = "SNAP categorical eligibility"
        documentation = (
            "Whether this SPM unit is eligible for SNAP benefits via participation "
            "in other programs. While gov.contrib.snap.abolish_bbce.in_effect is "
            "true, eligibility for a non-cash TANF benefit (broad-based categorical "
            "eligibility) no longer qualifies the unit, following the removal of "
            "7 CFR 273.2(j)(2)(i)(B)-(C), (ii) and (iii) in USDA's proposed rule "
            "(91 FR 72454). SSI receipt by all members and TANF cash receipt keep "
            "qualifying the unit as in the baseline. As in the baseline, the test "
            "that every member receives TANF assistance or SSI and the general "
            "assistance routes are not modeled. The proposed rule's change from "
            "cash to assistance as defined at 45 CFR 260.31(a) is not modeled. "
            "Pennsylvania's TANF authorization route applies while the reform "
            "is inactive. Keeping "
            "units in which only some members receive TANF cash overstates the "
            "eligibility that remains, and counting only cash understates it for "
            "units that receive other assistance under 45 CFR 260.31(a)."
        )
        definition_period = MONTH
        reference = (
            "https://www.govinfo.gov/content/pkg/USCODE-2019-title7/html/USCODE-2019-title7-chap51-sec2014.htm",
            "https://www.govinfo.gov/content/pkg/FR-2026-11-10/pdf/2026-22936.pdf#page=11",
        )

        def formula(spm_unit, period, parameters):
            p = parameters(period).gov
            if not p.contrib.snap.abolish_bbce.in_effect:
                return baseline_categorical_eligibility.formula(
                    spm_unit, period, parameters
                )

            # Proposed 7 CFR 273.2(j)(2)(i) keeps only the TANF assistance
            # and SSI routes; (ii)-(iv) are reserved.
            programs = [
                program
                for program in p.usda.snap.categorical_eligibility
                if program != "is_tanf_non_cash_eligible"
            ]
            spm_level_programs = [program for program in programs if program != "ssi"]
            person = spm_unit.members
            receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
            all_members_receive_ssi = spm_unit.all(receives_ssi)
            return (
                all_members_receive_ssi
                | (add(spm_unit, period, spm_level_programs) > 0)
                | spm_unit("receives_tanf", period)
            )

    class reform(Reform):
        def apply(self):
            self.update_variable(meets_snap_categorical_eligibility)

    return reform


def create_abolish_snap_bbce_reform(parameters, period, bypass: bool = False):
    if bypass:
        return create_abolish_snap_bbce()

    p = parameters.gov.contrib.snap.abolish_bbce

    reform_active = False
    current_period = period_(period)

    for _ in range(STRUCTURAL_REFORM_CHECK_YEARS):
        if p(current_period).in_effect:
            reform_active = True
            break
        current_period = current_period.offset(1, "year")

    if reform_active:
        return create_abolish_snap_bbce()
    else:
        return None


abolish_snap_bbce = create_abolish_snap_bbce_reform(None, None, bypass=True)
