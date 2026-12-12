from policyengine_us.model_api import *


class nj_wfnj_years_since_us_entry(Variable):
    value_type = float
    entity = Person
    label = "Years since US entry for New Jersey WFNJ"
    unit = "year"
    definition_period = MONTH
    defined_for = StateCode.NJ
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=60"  # N.J.A.C. 10:90-2.10(b)2i

    def formula(person, period, parameters):
        return person("years_since_us_entry", period.this_year)
