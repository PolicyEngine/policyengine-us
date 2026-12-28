from policyengine_us.model_api import *


class ny_heap_is_excluded_person(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Person excluded from the New York HEAP household"
    defined_for = StateCode.NY
    # Chapter 8 D.4(a)(3), PDF page 36, covers foster care.
    reference = (
        "https://otda.ny.gov/programs/heap/HEAP-manual.pdf#page=36",
        "https://www.law.cornell.edu/regulations/new-york/18-NYCRR-393.4",
    )
    documentation = (
        "18 NYCRR 393.4(b) counts relatives, including children receiving SSI "
        "in a parent's home, despite the manual's Code C exclusion in Chapter 8 "
        "D.4(a)(5). Foster adults and children are excluded. Unrelated roomers "
        "and boarders cannot be identified separately."
    )

    def formula(person, period, parameters):
        # January approximates foster status in the application month.
        return person("is_in_foster_care", period.first_month)
