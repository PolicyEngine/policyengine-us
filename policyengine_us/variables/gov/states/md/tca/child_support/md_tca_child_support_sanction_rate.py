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
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.10.aspx",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/1000-Non-Compliance/1004%20Child%20Support%20Sanctions%20rev%2011.22.doc",
    )

    def formula(spm_unit, period, parameters):
        noncooperating = spm_unit("md_tca_child_support_noncooperation", period)
        enrolled = spm_unit("is_tanf_enrolled", period)
        p = parameters(period).gov.states.md.tca.child_support.sanction
        # Recipients lose a share of the entire grant. Applicants who do not
        # cooperate are denied, since cooperation is a condition of
        # eligibility (COMAR 07.03.03.10 A; TCA Manual Section 1004).
        rate = where(enrolled, p.rate, 1)
        return where(noncooperating, rate, 0)
