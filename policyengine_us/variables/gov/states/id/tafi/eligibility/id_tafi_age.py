from policyengine_us.model_api import *


class id_tafi_age(Variable):
    value_type = float
    entity = Person
    label = "Age in the Idaho TAFI eligibility month"
    documentation = "Age for the eligibility month. 999 uses age_in_month, which defaults to annual age."
    # An age holds in every month. A flow would split a yearly entry over twelve months.
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 999.0


def age_in_tafi_month(person, period):
    age = person("id_tafi_age", period)
    return where(age == id_tafi_age.default_value, person("age_in_month", period), age)
