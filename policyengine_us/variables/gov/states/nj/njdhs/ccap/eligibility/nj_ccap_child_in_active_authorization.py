from policyengine_us.model_api import *


class nj_ccap_child_in_active_authorization(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.NJ
    default_value = False
    label = "Child has an active New Jersey CCAP authorization"
    documentation = (
        "True while this child remains covered by an active authorization "
        "(including a sibling-aligned extension) granted before the child "
        "reached the applicable age limit. Set to false at initial "
        "determination, at redetermination or when coverage ends."
    )
    reference = (
        # 45 CFR 98.20(a)(1)(i), 98.21(a)(1)(ii)(F) and (d), PDF pages 1-3
        "https://www.govinfo.gov/content/pkg/CFR-2025-title45-vol1/pdf/CFR-2025-title45-vol1-sec98-21.pdf#page=1",
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/CCDF_State_Plan_for_New_Jersey_FFY22-24.pdf#page=78",
        "https://acf.gov/sites/default/files/documents/occ/NJ-Accepted-ACF118-CCDF-FFY-2025-2027-Appendix.pdf#page=2",
        "https://www.childcarenj.gov/ChildCareNJ/media/media_library/Max_CC_Payment_Rates.pdf#page=1",
    )
