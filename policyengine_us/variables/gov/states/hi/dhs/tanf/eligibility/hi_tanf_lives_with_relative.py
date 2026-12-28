from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._home import has_relative_at_home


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
        "An adult or independent minor parent in the same home and family or "
        "SPM unit stands for the specified relative. A spouse does not count."
    )

    def formula(person, period, parameters):
        caretaker = (person("age_in_month", period) >= 18) | person(
            "hi_tanf_independent_minor_parent", period
        )
        return has_relative_at_home(person, caretaker)
