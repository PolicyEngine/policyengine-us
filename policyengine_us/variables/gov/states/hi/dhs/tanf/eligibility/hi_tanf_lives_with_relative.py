from policyengine_us.model_api import *


class hi_tanf_lives_with_relative(Variable):
    value_type = bool
    entity = Person
    label = "Lives with somebody who can be a Hawaii TANF specified relative"
    definition_period = MONTH
    # PDF pages 8-9
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=8"
    )
    defined_for = StateCode.HI
    documentation = (
        "Another adult or an independent minor parent in the same family stands "
        "for the specified relative."
    )

    def formula(person, period, parameters):
        caretaker = (person("age_in_month", period) >= 18) | person(
            "hi_tanf_independent_minor_parent", period
        )
        # A spouse isn't a specified relative.
        self_and_spouse = person.marital_unit.sum(caretaker)
        return person.family.sum(caretaker) > self_and_spouse
