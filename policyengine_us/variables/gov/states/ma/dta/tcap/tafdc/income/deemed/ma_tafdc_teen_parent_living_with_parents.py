from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class ma_tafdc_teen_parent_living_with_parents(Variable):
    value_type = bool
    entity = Person
    label = "Teen parent living with their own parents under the Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC)"
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-236"
    defined_for = StateCode.MA

    def formula(person, period, parameters):
        # A person younger than the age threshold whose parent_1_id or parent_2_id names
        # a co-resident parent in the same SPM unit, and whom a co-resident child's
        # parent id names as a parent.
        p = parameters(
            period
        ).gov.states.ma.dta.tcap.tafdc.eligibility.income_limit.teen_parent
        young = person("age", period) < p.age_threshold
        spm_unit = person.spm_unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, period)
        lives_with_parent = ((first >= 0) & (spm_unit[first] == spm_unit)) | (
            (second >= 0) & (spm_unit[second] == spm_unit)
        )
        has_child = linked_child_count(person, period) > 0
        return young & lives_with_parent & has_child
