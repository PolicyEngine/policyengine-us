from policyengine_us.model_api import *
from policyengine_core.errors import VariableNotFoundError


class medicaid_regular_coverage_in_service_month(Variable):
    value_type = bool
    entity = Person
    label = "Regular Medicaid coverage in the emergency service month"
    definition_period = MONTH
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.139",
        "https://uscode.house.gov/us/usc/t42/s1396b/#v-2",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho26001.pdf#page=19",
    )
    documentation = "Include any ordinary coverage paying for the care, including state-funded continuation. Annual enrollment alone is a fallback when no monthly determination is available."

    def formula(person, period, parameters):
        enrolled = person("medicaid_enrolled", period.this_year)
        coverage = "medicaid_covered_in_month_if_enrolled"
        try:
            return enrolled & person(coverage, period)
        except VariableNotFoundError as error:
            if error.variable_name != coverage:
                raise
            return enrolled
