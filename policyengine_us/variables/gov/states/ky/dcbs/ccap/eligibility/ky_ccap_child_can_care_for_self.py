from policyengine_us.model_api import *


class ky_ccap_child_can_care_for_self(Variable):
    value_type = bool
    entity = Person
    label = "Child can care for themselves for Kentucky CCAP"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.KY
    reference = (
        "https://apps.legislature.ky.gov/law/kar/titles/922/002/160/",
        "https://www.chfs.ky.gov/agencies/dcbs/dcc/Documents/Volume%208%20Child%20Care%20Assistance%20Program.pdf#page=39",
    )
    documentation = (
        "Under 922 KAR 2:160 Section 3(1)(b), enter yes for a child aged "
        "13 to 18 whom no health professional has found physically or mentally "
        "incapable of caring for themselves. For Kentucky child care aid, "
        "this answer takes priority even if the child has a disability or "
        "developmental delay or you entered yes in is_incapable_of_self_care. "
        "If a court supervises the child, also enter yes in "
        "is_under_court_supervision. Court supervision qualifies the child "
        "regardless of this answer. This entry applies to one child. For each "
        "sibling who cannot care for themselves, enter yes in that sibling's "
        "is_incapable_of_self_care. Leave this entry out for a child "
        "with an SSI award letter "
        "or an Individual Education Program, which Kentucky also accepts as "
        "proof (Volume 8, MS 3005), and for a child whom Kentucky covers as "
        "a federal priority, which the model doesn't track. The default no "
        "means not entered."
    )
