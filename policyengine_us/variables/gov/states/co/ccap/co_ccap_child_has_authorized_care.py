from policyengine_us.model_api import *


class co_ccap_child_has_authorized_care(Variable):
    value_type = bool
    entity = Person
    label = "Child has a current Colorado CCAP care authorization"
    documentation = (
        "Supply this for each child and month with an active authorization "
        "between application and redetermination. An authorization selects "
        "continuation unless the unit reports an application or redetermination "
        "for that month. Stop reporting the authorization when the county "
        "terminates it during the eligibility period under section 3.114(A). "
        "If care resumes without a month's gap after income above the limit "
        "closed the case, also enter the successful application, review or "
        "approval in its month. "
        "After an earlier month of authorized care, report no active authorizations "
        "and set co_ccap_is_in_entry_process and co_ccap_is_in_re_determination_process "
        "to false for each closed month. Without earlier authorized care, these "
        "entries can also mean an open case between reviews. Set co_ccap_eligible "
        "to false from the month the county closes the case. In a calculation "
        "with several families, enter co_ccap_eligible for every family that "
        "month because an omitted decision defaults to false."
    )
    reference = (
        # 8 CCR 1403-1 3.114(A), (B)(1) and 3.132(A), PDF pages 60-61, 125
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=60",
    )
    definition_period = MONTH
    defined_for = StateCode.CO

    def formula(person, period, parameters):
        return False
