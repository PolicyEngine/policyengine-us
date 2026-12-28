from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class nm_works_has_qualifying_caretaker(Variable):
    value_type = bool
    entity = Person
    label = "Child lives with a qualifying New Mexico Works caretaker"
    definition_period = MONTH
    defined_for = StateCode.NM
    reference = "https://www.srca.nm.gov/parts/title08/08.102.0400.html"
    documentation = (
        "Whether the child lives with a qualifying parent, guardian or relative. "
        "When parent IDs are unavailable, a related tax dependent living with "
        "an adult tax-unit head or spouse in the same SPM unit is a proxy. "
        "Set this directly for other qualifying caretakers or to correct the proxy."
    )

    def formula(person, period):
        year = period.this_year
        first_parent, second_parent = co_resident_parent_indices(person, year)
        has_parent = (first_parent >= 0) | (second_parent >= 0)

        # Require a co-resident filer in the child's SPM unit.
        adult_filer = person("is_tax_unit_head_or_spouse", year) & (
            person("age_in_month", period) >= 18
        )
        tax_unit = person.tax_unit
        spm_unit_ids = person.spm_unit.reference_entity.members_entity_id
        same_spm_unit = tax_unit.min(spm_unit_ids) == tax_unit.max(spm_unit_ids)
        proxy = (
            person("is_tax_unit_dependent", year)
            & person("is_related_to_head_or_spouse", year)
            & same_spm_unit
            & tax_unit.any(adult_filer)
        )
        return where(has_parent_ids(person, year), has_parent, proxy)
