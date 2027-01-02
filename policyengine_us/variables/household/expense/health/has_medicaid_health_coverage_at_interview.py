from policyengine_us.model_api import *


class has_medicaid_health_coverage_at_interview(Variable):
    value_type = bool
    entity = Person
    label = "Person currently has Medicaid health coverage"
    definition_period = YEAR
    documentation = """
    What a survey respondent said about Medicaid. No rule reads it. Datasets can
    use it to set inputs, and it can be compared with medicaid_enrolled, which
    the model calculates. To tell the model that a person has Medicaid, use
    receives_medicaid.
    """
