from policyengine_us.model_api import *


class ky_ccap_has_protection_permanency_referral(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kentucky CCAP Protection and Permanency (CCBP/CCRP) child-care referral"
    documentation = (
        "True when the assistance unit has an authorized Protection and "
        "Permanency child-care referral (CCBP or CCRP case under Kentucky "
        "CCAP Manual MS 1535, MS 2000, and MS 3580), which waives the "
        "$1,000,000 family resource limit."
    )
    definition_period = MONTH
    default_value = False
    defined_for = StateCode.KY
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLVIII.pdf#page=30",
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLVIII.pdf#page=85",
        "https://manuals-sp-chfs.ky.gov/C3/Pages/C3-4-Preventive-Child-Care-Assistance.aspx",
    )
