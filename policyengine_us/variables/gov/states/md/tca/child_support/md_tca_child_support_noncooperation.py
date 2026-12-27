from policyengine_us.model_api import *


class md_tca_child_support_noncooperation(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Maryland TCA child support noncooperation without good cause"
    documentation = "Whether an adult member or minor parent of the Maryland Temporary Cash Assistance unit, or a needy or non-needy caretaker relative applying for or receiving assistance for the unit's children, has been found not to cooperate with child support requirements without adequate reason or good cause, after the conciliation period and adverse action notice. Caretaker relatives are covered because the agency requires them to cooperate as well (FIA Action Transmittal 21-19; TCA Manual Section 1004)."
    definition_period = MONTH
    defined_for = StateCode.MD
    default_value = False
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText?article=ghu&section=5-312&enactments=false",
        "https://dsd.maryland.gov/regulations/Pages/07.03.03.10.aspx",
        "https://dhs.maryland.gov/documents/FIA/Action%20Transmittals-AT%20-%20Information%20Memo-IM/AT-IM2021/21-19%20AT%20-%20Amended%20TCA%20Sanction%20(HB1313).pdf#page=4",
        "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/1000-Non-Compliance/1004%20Child%20Support%20Sanctions%20rev%2011.22.doc",
    )
