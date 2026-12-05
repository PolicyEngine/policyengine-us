from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ma_tafdc_excluded_from_teen_parent_unit(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from a teen parent's filing unit under the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC)"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236"
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        # Members of the tax unit of a parent whose income is deemed to a teen parent,
        # other than the teen parent and the teen parent's children. These are the teen
        # parent's parents, a stepparent on their return and their other dependents.
        # Their income is not counted directly and they are not in the teen parent's
        # filing unit.
        teen_parent = person("ma_tafdc_teen_parent_living_with_parents", period)
        deeming_parent = person("ma_tafdc_teen_parent_deeming_parent", period)
        first, second = co_resident_parent_indices(person, period)
        child_of_teen_parent = ((first >= 0) & teen_parent[first]) | (
            (second >= 0) & teen_parent[second]
        )
        in_deeming_tax_unit = person.tax_unit.any(deeming_parent)
        return in_deeming_tax_unit & ~teen_parent & ~child_of_teen_parent
