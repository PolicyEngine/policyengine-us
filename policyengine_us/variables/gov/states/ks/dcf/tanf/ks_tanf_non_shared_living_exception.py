from policyengine_us.model_api import *


class ks_tanf_non_shared_living_exception(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Kansas TANF exception to shared-living payment standards"
    documentation = (
        "Whether the unit keeps the non-shared (Table I) standard this month "
        "under an exception in Appendix F-4 although someone outside the plan "
        "lives in the home. The model finds one exception itself: the only "
        "excluded person is an SSI recipient with the one-third reduction."
    )
    definition_period = MONTH
    defined_for = StateCode.KS
    reference = (
        "https://www.sos.ks.gov/publications/KAR/2022/2022_KAR_Volumes_Book_3.pdf#page=29",
        "https://content.dcf.ks.gov/ees/keesm/appendix/F-4_TAFtable07_11.pdf#page=1",
    )
