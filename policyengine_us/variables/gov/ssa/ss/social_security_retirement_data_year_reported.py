from policyengine_us.model_api import *


class social_security_retirement_data_year_reported(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    label = "Reported Social Security retirement benefit in its data year"
    unit = USD
    documentation = "The annual retirement benefit reported for social_security_retirement_data_year, which the data-year projection projects to the scoring year. A pure input with no formula and no uprating, default or other: a file for any scoring year carries it unchanged. A zero amount beside a data year keeps the record on the reported route."
