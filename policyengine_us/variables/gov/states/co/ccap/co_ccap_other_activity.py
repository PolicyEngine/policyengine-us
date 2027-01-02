from policyengine_us.model_api import *


class COCCAPOtherActivity(Enum):
    NONE = "No other eligible activity"
    JOB_SEARCH = "Approved job search after qualifying cessation"
    PROTECTED_BREAK = "Protected break from an eligible activity"
    BUSINESS_LAUNCH = "Approved self-employment launch"
    COLORADO_WORKS = "Allowable Colorado Works activity under an individualized plan"
    SUBSTANCE_USE_TREATMENT = "Qualifying substance use disorder treatment"


class co_ccap_other_activity(Variable):
    value_type = Enum
    possible_values = COCCAPOtherActivity
    default_value = COCCAPOtherActivity.NONE
    entity = Person
    label = "Other approved Colorado CCCAP activity for the month"
    documentation = (
        "Report an approved activity for the caretaker only in a month it "
        "covers. Use job search after a qualifying cessation if the prior "
        "determination and the authorized search period cover this month. "
        "Use a protected break, business launch, Colorado Works plan, or "
        "qualifying treatment only while the applicable conditions are met. "
        "Treatment must be licensed, appropriately endorsed, and at intensive "
        "outpatient level or higher. Approval can cover up to one year per "
        "instance."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    # PDF pages 18-21, 30, 35
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=18"

    def formula(person, period, parameters):
        # Verification applies to the reported month.
        return person.filled_array(COCCAPOtherActivity.NONE.index)
