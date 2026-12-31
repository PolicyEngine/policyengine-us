from policyengine_us.model_api import *


class age(Variable):
    value_type = float
    entity = Person
    label = "age"
    documentation = "The age the person reaches by the end of the year: birth_year is the year minus this."
    definition_period = YEAR
    default_value = 40
