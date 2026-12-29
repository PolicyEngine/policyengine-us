from policyengine_us.model_api import *


class wi_works_in_employment_position(Variable):
    value_type = bool
    entity = Person
    label = "Participating in a Wisconsin Works employment position"
    definition_period = MONTH
    reference = "https://docs.legis.wisconsin.gov/statutes/statutes/49/iii/148/1m/a/1"
