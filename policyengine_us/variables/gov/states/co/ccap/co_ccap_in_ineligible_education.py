from policyengine_us.model_api import *


class co_ccap_in_ineligible_education(Variable):
    value_type = bool
    entity = Person
    label = "Enrolled only in education that doesn't count as a Colorado Child Care Assistance Program activity"
    documentation = (
        "Set to true for a student whose only study goes beyond a first "
        "bachelor's degree, such as graduate school or a second bachelor's "
        "degree. Study counts unless this is true."
    )
    definition_period = YEAR
    defined_for = StateCode.CO
    # 3.111(G)(4)(a)(1), PDF pages 39-40
    reference = "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=39"
