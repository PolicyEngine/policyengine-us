from policyengine_us.model_api import *


class tx_snap_meets_allotment_requirement(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    default_value = True
    defined_for = StateCode.TX
    label = "Meets Texas SNAP allotment requirement"
    documentation = (
        "Texas denies SNAP to households of three or more whose ongoing "
        "allotment is zero. Initial-month issuance rules are separate."
    )
    reference = (
        # Texas Works Handbook A-2322, revision 06-4, effective October 1, 2006:
        # the oldest copy found. The rule covers every year the model computes.
        "https://web.archive.org/web/20071120142259/http://www.dads.state.tx.us/handbooks/TexasWorks/A/2300/2322.htm",
        # Texas Works Handbook A-1341, SNAP income limits and eligibility tests.
        "https://fhb.hhs.texas.gov/handbooks/texas-works-handbook/a-1340-income-limits#A1341",
        # 7 CFR 273.10(e)(2)(iii).
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec273-10.pdf#page=8",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.usda.snap
        size = spm_unit("snap_unit_size", period)
        allotment = spm_unit("snap_allotment_before_eligibility", period)
        # Calculating the regular payment here would require eligibility.
        if has_input_for_period(spm_unit.simulation, "snap_normal_allotment", period):
            allotment = max_(allotment, spm_unit("snap_normal_allotment", period))
        return where(
            size > p.min_allotment.maximum_household_size,
            np.round(allotment, 2) > 0,
            True,
        )
