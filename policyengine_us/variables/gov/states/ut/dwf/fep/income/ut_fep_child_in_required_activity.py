from policyengine_us.model_api import *


class ut_fep_child_in_required_activity(Variable):
    value_type = bool
    entity = Person
    label = "Participates in required Utah FEP employment or training"
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/b20180515.pdf#page=136"
    defined_for = StateCode.UT
    documentation = (
        "Includes school when it satisfies the child's required employment or "
        "training activity. Report participation for the applicable month."
    )

    def formula(person, period, parameters):
        return person.filled_array(False)
