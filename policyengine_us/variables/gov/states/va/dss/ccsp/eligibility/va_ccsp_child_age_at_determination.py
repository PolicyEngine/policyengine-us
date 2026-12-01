from policyengine_us.model_api import *


class va_ccsp_child_age_at_determination(Variable):
    value_type = int
    entity = Person
    label = "Age at the determination for the current Virginia CCSP certification"
    definition_period = MONTH
    unit = "year"
    defined_for = StateCode.VA
    reference = (
        "https://law.lis.virginia.gov/admincode/title8/agency20/chapter790/section20/"
    )

    def formula(person, period, parameters):
        return person("age", period.this_year)
