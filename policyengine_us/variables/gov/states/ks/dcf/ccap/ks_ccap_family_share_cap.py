from policyengine_us.model_api import *


class ks_ccap_family_share_cap(Variable):
    value_type = float
    entity = SPMUnit
    label = "Kansas CCAP assessed share cap for an ongoing plan"
    documentation = (
        "Set to the family's assessed monthly share during a guaranteed "
        "eligibility period to allow a lower share and prevent an increase. "
        "Supply the cap for each protected month. Leave it unset for a new plan, "
        "at review, or when case history is unknown."
    )
    unit = USD
    definition_period = MONTH
    default_value = -1
    defined_for = StateCode.KS
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm7540.htm",
        "https://content.dcf.ks.gov/ees/KEESM/Implem_Memo/2026_05_01_ccfpl_increase.html",
    )

    def formula(spm_unit, period, parameters):
        # An assessed share supplied for one month does not carry to a review.
        return -1
