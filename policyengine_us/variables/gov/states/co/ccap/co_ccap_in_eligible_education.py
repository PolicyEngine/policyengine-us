from policyengine_us.model_api import *


class co_ccap_in_eligible_education(Variable):
    value_type = bool
    entity = Person
    label = "Enrolled in education or training that counts as a Colorado Child Care Assistance Program activity"
    documentation = (
        "Defaults to reported secondary school or equivalent, technical "
        "training, or full- or part-time college enrollment. Set to true "
        "for other qualifying basic education or training and to false "
        "for graduate school or a second bachelor's degree. Use "
        "co_ccap_education_weeks_remaining to report when the county "
        "allotment for the activity runs out."
    )
    definition_period = YEAR
    defined_for = StateCode.CO
    reference = (
        # PDF pages 3, 20-21
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12277&fileName=8%20CCR%201403-1#page=3",
        # PDF pages 4, 39-40
        "https://www.sos.state.co.us/CCR/GenerateRulePdf.do?ruleVersionId=12658&fileName=8%20CCR%201403-1#page=4",
    )

    def formula(person, period, parameters):
        return (
            person("is_full_time_college_student", period)
            | person("is_part_time_college_student", period)
            | person("is_in_secondary_school", period)
            | person("technical_institution_student", period)
        )
