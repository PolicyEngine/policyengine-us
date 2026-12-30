from policyengine_us.model_api import *


class wv_medicaid_worker_student(Variable):
    entity = Person
    value_type = bool
    label = "West Virginia M-WIN student meets the attendance requirements"
    definition_period = MONTH
    documentation = (
        "Enter verified attendance including a reduced load for good cause or "
        "qualifying home study. Full-time enrollment is the default proxy. "
        "The income test separately checks age, marriage and household head "
        "status."
    )
    reference = "https://bfa.wv.gov/media/40020/download?inline#page=2137"
    defined_for = StateCode.WV

    def formula(person, period, parameters):
        return person("is_full_time_student", period.this_year)
