from policyengine_us.model_api import *


class wa_rca_is_full_time_college_student(Variable):
    value_type = bool
    entity = Person
    label = "Full-time college student for Washington RCA"
    definition_period = MONTH
    reference = "https://app.leg.wa.gov/WAC/default.aspx?cite=388-400-0030"

    def formula(person, period, parameters):
        return person("is_full_time_college_student", period.this_year)
