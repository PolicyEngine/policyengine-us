from policyengine_us.model_api import *


class wi_works_receives_ssdi(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Receiving SSDI this month for Wisconsin Works"
    reference = "https://dcf.wisconsin.gov/manuals/w-2-manual/Production/02/2.02.1_List_of_Criteria.htm"
    documentation = (
        "Report actual payment receipt when it differs from entitlement. "
        "Without a start year, positive annual benefits imply receipt all year."
    )

    def formula(person, period, parameters):
        year = period.this_year
        start_year = person("social_security_disability_entitlement_year", year)
        start_month = person("social_security_disability_entitlement_month", year)
        started = (start_year < period.start.year) | (
            (start_year == period.start.year) & (start_month <= period.start.month)
        )
        return started & (person("social_security_disability", year) > 0)
