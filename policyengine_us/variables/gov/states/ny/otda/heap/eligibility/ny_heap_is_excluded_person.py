from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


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
        "18 NYCRR 393.4(b) presumes relatives are members unless a household "
        "member provides evidence otherwise. This includes children on SSI "
        "living with parents despite the manual's Code C exclusion (8 D.4(a)(5)). "
        "Exclude adults and children in foster care in January, the application "
        "month proxy. December foster care also indicates a later placement unless "
        "a parent ID resolves in the home or a parent's own-child count covers "
        "everyone under 18 or in December foster care. A minor outside foster "
        "care in both months need not count themselves. Placements between "
        "those months may end in adoption. Unrelated roomers and boarders cannot "
        "be identified separately."
    )

    def formula(person, period, parameters):
        january = person("is_in_foster_care", period.first_month)
        december = person("is_in_foster_care", period.first_month.offset(11))
        first, second = co_resident_parent_indices(person, period)
        resident_parent = (first >= 0) | (second >= 0)
        child_age = parameters(
            period
        ).gov.states.ny.otda.heap.income.dependent_child_age
        minor = person("age", period) < child_age
        possible_children = person.household.sum(minor | december)
        own = person("own_children_in_household", period)
        # Compare each report separately. A minor can be a parent but cannot
        # be their own child. Other minors remain possible children.
        minor_parent = minor & ~january & ~december
        covers_children = (~minor & (own >= possible_children)) | (
            minor_parent & (own >= possible_children - 1)
        )
        all_own = person.household.any((own > 0) & covers_children)
        return january | (december & ~resident_parent & ~all_own)
