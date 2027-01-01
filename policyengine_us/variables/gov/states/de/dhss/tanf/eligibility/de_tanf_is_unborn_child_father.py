from policyengine_us.model_api import *


class de_tanf_is_unborn_child_father(Variable):
    value_type = bool
    entity = Person
    label = "Father of the Delaware TANF applicant's unborn child"
    definition_period = MONTH
    defined_for = StateCode.DE
    reference = "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/4000.pdf#page=18"
    documentation = (
        "Enter true for the father living with the pregnant applicant in "
        "the same assistance unit. An omitted relationship defaults to false."
    )

    def formula(person, period, parameters):
        return np.zeros(person.count, dtype=bool)
