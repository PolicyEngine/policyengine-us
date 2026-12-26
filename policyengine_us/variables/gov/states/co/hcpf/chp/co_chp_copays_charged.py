from policyengine_us.model_api import *


class co_chp_copays_charged(Variable):
    value_type = float
    entity = Person
    label = "Colorado CHP+ copayments charged to the member in the year"
    unit = USD
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.CO
    documentation = (
        "The total of the copayments the member's plan charged in the year for "
        "ambulance, emergency, imaging, inpatient, lab, outpatient, physician, "
        "prescription and urgent care services, such as from the member's "
        "receipts. A plan that charges copayments charges one for each visit "
        "and each prescription, and Rocky Mountain's high level charges $3 for "
        "a generic and $10 for a brand-name drug. Enter zero for a member who "
        "was charged none. The default of -1 means that no total is entered: "
        "co_chp then counts one copayment for each type of service, and the "
        "mean of the generic and brand-name amounts for prescriptions."
    )
    reference = (
        # PDF pages 22-25
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12687&fileName=10%20CCR%202505-3#page=22",
        # PDF pages 21-22, 24 and 82
        "https://web.archive.org/web/20260424070803id_/https://www.uhc.com/communityplan/assets/plandocuments/handbook/en/CO-RMHP-CHP%2B-Handbook-EN.pdf#page=21",
    )
