from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class ma_tafdc_teen_parent_deeming_parent(Variable):
    value_type = bool
    entity = Person
    label = "Parent whose income is deemed to a teen parent under the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC)"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236"
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        # A parent, named by a teen parent's parent_1_id or parent_2_id, who lives in
        # the teen parent's SPM unit. Per 106 CMR 704.236(A)(3), a stepparent's income
        # is excluded, so only the parents the ids name are deemed. The ids can also
        # name a stepparent (see parent_1_id), and a stepparent named that way is
        # deemed like a parent; leave a stepparent out of the ids to exclude them.
        teen_parent = person("ma_tafdc_teen_parent_living_with_parents", period)
        spm_unit = person.spm_unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, period)
        parents = np.concatenate(
            (
                first[teen_parent & (first >= 0)],
                second[teen_parent & (second >= 0)],
            )
        )
        children = np.concatenate(
            (
                np.flatnonzero(teen_parent & (first >= 0)),
                np.flatnonzero(teen_parent & (second >= 0)),
            )
        )
        same_unit = spm_unit[parents] == spm_unit[children]
        return np.bincount(parents[same_unit], minlength=person.count) > 0
