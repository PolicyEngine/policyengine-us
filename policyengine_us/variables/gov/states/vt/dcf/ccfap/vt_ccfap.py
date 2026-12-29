from policyengine_us.model_api import *


class vt_ccfap(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = "vt_ccfap_eligible"
    label = "Vermont Child Care Financial Assistance Program benefit"
    reference = (
        # PDF page 13 covers actual attendance and page 17 the family's remaining fee.
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=13",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=17",
        "https://outside.vermont.gov/dept/DCF/Policies%20Procedures%20Guidance/CDD.1105-Asset-Limit.pdf#page=2",
        "https://legislature.vermont.gov/statutes/section/33/035/03512",
        "https://legislature.vermont.gov/statutes/section/33/035/03514",
    )

    # Each provider payment already excludes children who fail the asset test
    # and deducts the share assigned to that child.
    adds = ["vt_ccfap_child_payment"]
