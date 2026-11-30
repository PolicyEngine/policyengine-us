from policyengine_us.model_api import *


class co_ccap_education_weeks_remaining(Variable):
    value_type = int
    entity = Person
    label = "Approved Colorado CCCAP education weeks remaining"
    documentation = (
        "County-approved weeks of care still available for the qualifying "
        "education activity in this month. Use zero when the allotment is "
        "exhausted. Leave unset when weeks are unknown or no limit applies."
    )
    definition_period = MONTH
    defined_for = StateCode.CO
    default_value = -1
    # PDF pages 20-21
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=20"
