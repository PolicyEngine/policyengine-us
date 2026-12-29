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
        "receipts. Enter a total only if CHP+ covered all the expenses entered "
        "for these nine services while the person was a member. Otherwise leave "
        "the total out. The expenses must include every visit and prescription "
        "whose copayment is in the total. Leave out charges above the family's "
        "yearly maximum (co_chp_out_of_pocket_maximum), because the model takes "
        "off the whole total. A plan charges a copayment for each visit and each "
        "prescription that is subject to a copayment. Preventive services are "
        "exempt. The emergency copayment is waived when the visit ends in a "
        "hospital stay. Rocky Mountain's high level charges $3 for a generic "
        "and $10 for a brand-name drug. Enter zero for a member who was charged "
        "none. The default of -1 means that no total is entered: "
        "co_chp then counts one copayment for each type of service, and the "
        "mean of the generic and brand-name amounts for prescriptions."
    )
    reference = (
        # PDF pages 22-25
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12687&fileName=10%20CCR%202505-3#page=22",
        # PDF pages 21-22, 24 and 82
        "https://web.archive.org/web/20260424070803id_/https://www.uhc.com/communityplan/assets/plandocuments/handbook/en/CO-RMHP-CHP%2B-Handbook-EN.pdf#page=21",
    )
