from policyengine_us.model_api import *


class railroad_benefits_excluding_minors(Variable):
    value_type = float
    entity = Person
    label = "Recurring railroad benefits of an adult"
    unit = USD
    definition_period = YEAR
    documentation = (
        "railroad_benefits_excluding_retroactive_lump_sum for an adult, and $0 for a "
        "person under 18, such as a child who receives a survivor annuity. Programs "
        "that count only parents' or guardians' income read this amount."
    )

    def formula(person, period, parameters):
        railroad = person("railroad_benefits_excluding_retroactive_lump_sum", period)
        return person("is_adult", period) * railroad
