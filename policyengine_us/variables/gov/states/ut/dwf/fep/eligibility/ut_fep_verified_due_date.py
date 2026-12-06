from policyengine_us.model_api import *


class ut_fep_verified_due_date(Variable):
    value_type = date
    default_value = date.min
    entity = Person
    label = "Medically verified due date of an ongoing pregnancy for Utah FEP"
    documentation = (
        "Supply the verified expected delivery date for each month in which "
        "the pregnancy is ongoing and medical verification is available."
    )
    definition_period = MONTH
    reference = "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=200"

    def formula(person, period, parameters):
        return person.filled_array(date.min, dtype="datetime64[D]")
