from policyengine_us.model_api import *


class is_parent_or_grandparent_of_filer_or_spouse(Variable):
    value_type = bool
    entity = Person
    label = "Is a parent or grandparent of the filer or spouse"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/uscode/text/26/152#d_2_C"

    def formula(person, period, parameters):
        return person("is_parent_of_filer_or_spouse", period) | person(
            "is_grandparent_of_filer_or_spouse", period
        )
