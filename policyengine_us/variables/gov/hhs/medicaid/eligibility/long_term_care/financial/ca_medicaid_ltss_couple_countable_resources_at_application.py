from policyengine_us.model_api import *


class ca_medicaid_ltss_couple_countable_resources_at_application(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = -1
    label = "California Medi-Cal LTSS couple countable resources at application"
    documentation = (
        "Combined nonexempt countable property of an institutionalized spouse "
        "and community spouse at Medi-Cal application (Cal. Welf. & Inst. "
        "Code § 14006.2; ACWDL 90-01 § 50490.5). Negative sentinel (-1) falls "
        "back to medicaid_ltss_couple_countable_resources_at_first_institutionalization."
    )
    reference = (
        "https://www.dhcs.ca.gov/wp-content/uploads/2025/10/c90-01.pdf#page=102",
        "https://www.dhcs.ca.gov/wp-content/uploads/2026/04/26-02.pdf#page=3",
    )

    def formula(person, period, parameters):
        return person.empty_array() - 1.0
