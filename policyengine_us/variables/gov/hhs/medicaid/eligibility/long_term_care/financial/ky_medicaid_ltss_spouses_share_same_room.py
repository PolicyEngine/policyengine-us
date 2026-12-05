from policyengine_us.model_api import *


class ky_medicaid_ltss_spouses_share_same_room(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Kentucky Medicaid LTSS spouses share the same room in an institution"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when both married spouses are institutionalized in the same "
        "Kentucky facility and share the same room. Under Kentucky DCBS "
        "MS 3540 (p. 273) and 907 KAR 20:040, the optional couple budget "
        "after the month of separation applies only when both spouses share "
        "a room; continuing spouses in separate rooms of the same facility "
        "are budgeted individually."
    )
    reference = (
        "https://www.chfs.ky.gov/agencies/dcbs/dfs/Documents/OMVOLIVA.pdf#page=273",
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/040/",
    )
