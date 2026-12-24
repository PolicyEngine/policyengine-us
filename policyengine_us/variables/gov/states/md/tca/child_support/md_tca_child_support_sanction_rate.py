from policyengine_us.model_api import *


class md_tca_child_support_sanction_rate(Variable):
    value_type = float
    entity = SPMUnit
    label = "Maryland TCA child support sanction rate"
    unit = "/1"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=ghu&section=5-312&enactments=false",
        "https://dhs.maryland.gov/documents/FIA/Action%20Transmittals-AT%20-%20Information%20Memo-IM/AT-IM2021/21-19%20AT%20-%20Amended%20TCA%20Sanction%20(HB1313).pdf#page=4",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/1000-Non-Compliance/1004%20Child%20Support%20Sanctions%20rev%2011.22.doc",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.md.tca.child_support.sanction
        # Before July 2021 noncooperation ended eligibility instead of
        # reducing the grant (md_tca_child_support_eligible).
        if not p.in_effect:
            return spm_unit.empty_array()
        noncooperating = spm_unit("md_tca_child_support_noncooperation", period)
        enrolled = spm_unit("is_tanf_enrolled", period)
        # Recipients lose a share of the entire grant. Noncooperating
        # applicants are denied in md_tca_child_support_eligible instead.
        return where(noncooperating & enrolled, p.rate, 0)
