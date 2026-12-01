from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class wv_works_is_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "West Virginia WORKS dependent minor child"
    definition_period = MONTH
    reference = (
        # PDF pages 335–337, 345–346
        "https://bfa.wv.gov/media/40020/download?inline#page=335",
        "https://bfa.wv.gov/media/39875/download?inline#page=6",
    )
    documentation = (
        "Supply the child's status in the WV WORKS assistance group when "
        "known. The formula uses the SPM unit to approximate the group."
    )
    defined_for = StateCode.WV

    def formula_1999_06_11(person, period, parameters):
        year = period.this_year
        first, second = co_resident_parent_indices(person, year)
        unit = person.spm_unit.reference_entity.members_entity_id
        has_parent_in_unit = ((first >= 0) & (unit[first] == unit)) | (
            (second >= 0) & (unit[second] == unit)
        )

        p = parameters(period).gov.states.wv.dhhr.works.income
        is_minor = person("monthly_age", period) < p.earned_income_exemption_age_limit
        is_parent = person("is_parent", year)
        # Without parent IDs, infer a caretaker from an adult in the unit.
        # In an all-minor unit, an identified parent can have dependent children.
        has_caretaker = person.spm_unit.any(~is_minor) | (
            ~is_parent & person.spm_unit.any(is_parent)
        )
        inferred_dependent = ~has_parent_ids(person, year) & has_caretaker
        return is_minor & (has_parent_in_unit | inferred_dependent)
