from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.md.msde.ccs.md_ccs_countable_income import (
    annual_assessment,
)


def annual_copay_limit(spm_unit, period, parameters):
    """Apply exemptions and the nonnegative income cap before allocating copays."""
    p = parameters(period).gov.states.md.msde.ccs.copay

    # TCA/SSI recipients pay $0 copayment per COMAR 13A.14.06.12A(1).
    # We don't track TANF applicants separately from recipients at the
    # moment; the regulation covers both.
    is_tca = spm_unit("is_tanf_enrolled", period)
    receives_ssi = (add(spm_unit, period, ["ssi"]) > 0) | (
        add(spm_unit, period, ["receives_ssi"]) > 0
    )

    # SNAP/WIC recipients have copayments waived per Chapter 525 of 2022
    # (HB 995). Uses bare-input receives_snap (SPMUnit) and receives_wic
    # (Person, summed) rather than the computed snap/wic benefits to
    # avoid the cycle through snap_dependent_care_deduction → childcare_expenses → md_ccs.
    is_snap = spm_unit("receives_snap", period)
    is_wic = add(spm_unit, period, ["receives_wic"]) > 0
    # Chapter 525 of 2022 § 9.5-113(C)(D)(1)(III) also waives copays for
    # Housing Choice Voucher (Section 8) recipients. We don't model that
    # waiver at the moment: reading the computed housing_assistance would
    # create a cycle (housing_assistance → hud_adjusted_income →
    # childcare_expenses → md_ccs), and we have no cycle-safe HCV-receipt
    # input yet.
    exempt = is_tca | receives_ssi | is_snap | is_wic
    annual_income = annual_assessment(spm_unit, period, parameters)
    if p.fpg_exempt_in_effect:
        exempt |= np.rint(annual_income * 10_000) <= np.rint(
            spm_unit("spm_unit_fpg", period.this_year) * 10_000
        )
    return where(exempt, 0, max_(annual_income * p.federal_cap_rate, 0))


class md_ccs_weekly_copay(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Maryland Child Care Scholarship (CCS) weekly copayment"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.12",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=ged&section=9.5-113",
        "https://mgaleg.maryland.gov/2024RS/Chapters_noln/CH_717_sb0362E.pdf#page=19",
        "https://mgaleg.maryland.gov/2022RS/Chapters_noln/CH_525_hb0995E.pdf#page=3",
    )

    def formula(spm_unit, period, parameters):
        scheduled_weekly = add(spm_unit, period, ["md_ccs_scheduled_weekly_copay"])
        limit = annual_copay_limit(spm_unit, period, parameters)
        return min_(scheduled_weekly, limit / WEEKS_IN_YEAR)
