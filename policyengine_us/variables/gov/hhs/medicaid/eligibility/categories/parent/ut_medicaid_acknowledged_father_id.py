from policyengine_us.model_api import *


class ut_medicaid_acknowledged_father_id(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.UT
    label = "Utah Medicaid ID of the father who acknowledged paternity"
    documentation = (
        "On the pregnant person, enter the person_id of the unmarried father "
        "who has acknowledged paternity on Form 941. Zero means no reported "
        "acknowledgment. Residence is checked separately."
    )
    reference = "https://oepmanuals.dhhs.utah.gov/400_Income_and_Household_Requirments/404-1_Parents_and_Caretaker_Relatives_Medically_Needy_Household_Composition.htm"
