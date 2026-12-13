from policyengine_us.model_api import *


class md_tca_child_support_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maryland TCA child support eligible"
    definition_period = MONTH
    defined_for = StateCode.MD
    reference = (
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.10.aspx",
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=ghu&section=5-312&enactments=false",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/1000-Non-Compliance/1004%20Child%20Support%20Sanctions%20rev%2011.22.doc",
    )

    def formula(spm_unit, period, parameters):
        noncooperating = spm_unit("md_tca_child_support_noncooperation", period)
        enrolled = spm_unit("is_tanf_enrolled", period)
        p = parameters(period).gov.states.md.tca.child_support.sanction
        # Cooperation is a condition of eligibility at application, so a
        # noncooperating applicant is denied (COMAR 07.03.03.10 A; TCA Manual
        # Section 1004). Before July 2021 a noncooperating recipient's entire
        # unit was ineligible (COMAR 07.03.03.10 D). From then on the
        # recipient stays eligible with a reduced grant (Md. Code, Human
        # Services § 5-312(e)(2)).
        # Limitation: at application, when a caretaker relative cooperates
        # for other related children but not for their own, Manual Section
        # 1004 denies only the caretaker and their own children and keeps a
        # child-only case for the others. No input identifies the children
        # involved, so the model denies the entire unit.
        stays_eligible = enrolled & p.in_effect
        return ~noncooperating | stays_eligible
