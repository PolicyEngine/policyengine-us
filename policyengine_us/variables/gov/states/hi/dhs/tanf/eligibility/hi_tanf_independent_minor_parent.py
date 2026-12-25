from policyengine_us.model_api import *


class hi_tanf_independent_minor_parent(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF independent minor parent"
    definition_period = MONTH
    # HAR 17-656.1-2
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=5"
    )
    defined_for = StateCode.HI
    documentation = (
        "A parent under 18 who heads the household or is the head's spouse. By "
        "default, a known parent under 18 whose family has no adult except a "
        "spouse. Parent ids or own_children_in_household make a parent known."
    )

    def formula(person, period, parameters):
        age = person("age_in_month", period)
        adult = age >= 18
        other_adults = person.family.sum(adult) > person.marital_unit.sum(adult)
        return (age < 18) & person("is_parent", period.this_year) & ~other_adults
