from policyengine_us.model_api import *


class ACPPellReceipt(Enum):
    NOT_STATED = "Not stated"
    YES = "Yes"
    NO = "No"


class acp_pell_received_before_freeze(Variable):
    value_type = Enum
    possible_values = ACPPellReceipt
    default_value = ACPPellReceipt.NOT_STATED
    entity = Person
    definition_period = YEAR
    label = "Pell Grant receipt before the ACP enrollment freeze"
    documentation = (
        "Had this person received a qualifying Pell Grant for the 2023–24 "
        "school year before ACP enrollment froze on February 8, 2024? "
        "Answer NO for a first grant in September 2024. Answer YES even if "
        "there was no 2024–25 award. NOT_STATED uses the annual grant estimate."
    )
    reference = (
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title47-section1752&edition=prelim",
        "https://docs.fcc.gov/public/attachments/DA-24-23A1.pdf#page=8",
    )
