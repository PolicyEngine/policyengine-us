from policyengine_us.model_api import *


class ks_dcf_csfp_snap_participant(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "SNAP participant for Kansas CSFP categorical eligibility"
    defined_for = StateCode.KS
    documentation = (
        "Person-level proxy for SNAP certification using reported unit receipt "
        "or a positive allotment and the model's SNAP member exclusion rules."
    )
    reference = (
        "https://www.dcf.ks.gov/services/ees/Documents/Food_Distribution_Programs/CSFPStatePlan.pdf#page=4",
        "https://www.govinfo.gov/content/pkg/CFR-2026-title7-vol4/pdf/CFR-2026-title7-vol4-sec247-9.pdf#page=1",
        "https://www.govinfo.gov/content/pkg/USCODE-2025-title7/html/USCODE-2025-title7-chap51-sec2015.htm",
    )

    def formula(person, period, parameters):
        # CSFP's income bypass requires the applicant's own SNAP
        # certification, not just another household member's participation.
        spm_unit = person.spm_unit
        unit_receives_snap = spm_unit("receives_snap", period) | (
            spm_unit("snap", period) > 0
        )
        return unit_receives_snap & ~person("is_snap_excluded_member", period)
