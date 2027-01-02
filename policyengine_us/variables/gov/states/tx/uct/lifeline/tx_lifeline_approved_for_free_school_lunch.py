from policyengine_us.model_api import *


class tx_lifeline_approved_for_free_school_lunch(Variable):
    value_type = bool
    entity = Person
    label = "Approved for free school lunch for Texas Lifeline"
    documentation = (
        "Enter true for a child approved for free lunch under the National "
        "School Lunch Program, including an approval still in effect after "
        "income rose. A reduced-price lunch paid for by Texas does not qualify. "
        "False means no approval was reported."
    )
    definition_period = YEAR
    defined_for = StateCode.TX
    reference = (
        "https://www.puc.texas.gov/agency/rulesnlaws/subrules/telecom/26.412/26.412.pdf#page=2",
        "https://www.ecfr.gov/current/title-7/section-245.6#p-245.6(c)",
    )
