from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ma_tafdc_teen_parent_sibling(Variable):
    value_type = bool
    entity = Person
    label = "Dependent child who is a sibling or half sibling of a teen parent living with their parents under the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC)"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-320"
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        # Per 106 CMR 704.320(B), a minor parent living with his or her parents
        # must be in the parents' assistance unit if that unit includes "a
        # dependent child who is a sibling or half sibling of the minor
        # parent". A sibling or half sibling shares at least one parent with
        # the teen parent, so this is a TAFDC dependent child, other than a
        # teen parent, whose parent_1_id or parent_2_id names a parent whose
        # income would be deemed to the teen parent.
        teen_parent = person("ma_tafdc_teen_parent_living_with_parents", period)
        deeming_parent = person("ma_tafdc_teen_parent_deeming_parent", period)
        dependent_child = person("ma_tafdc_eligible_dependent", period)
        first, second = co_resident_parent_indices(person, period)
        child_of_deeming_parent = ((first >= 0) & deeming_parent[first]) | (
            (second >= 0) & deeming_parent[second]
        )
        return child_of_deeming_parent & dependent_child & ~teen_parent
