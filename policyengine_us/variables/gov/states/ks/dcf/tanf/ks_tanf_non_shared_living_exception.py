from policyengine_us.model_api import *


class ks_tanf_non_shared_living_exception(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kansas TANF exception to shared-living payment standards"
    documentation = (
        "Whether the unit meets a Table I exception for this month, such as "
        "when the only excluded resident has a one-third SSI reduction."
    )
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = (
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=29",
        "https://content.dcf.ks.gov/ees/keesm/appendix/F-4_TAFtable07_11.pdf#page=1",
    )
