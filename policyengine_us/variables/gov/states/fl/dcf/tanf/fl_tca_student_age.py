from policyengine_us.model_api import *


class fl_tca_student_age(Variable):
    value_type = float
    entity = Person
    label = "Age in the Florida TCA budget month for the student earnings exclusion"
    definition_period = MONTH
    reference = "https://ffic.myflfamilies.com/manual/2400.pdf#page=26"
    documentation = (
        "Defaults to the reported annual age. Supply the age in the budget "
        "month when a birthday changes eligibility during the year."
    )

    def formula(person, period, parameters):
        return person("age", period.this_year)
