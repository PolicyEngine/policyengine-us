from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
        "Unless an ID names a parent at home, a related tax dependent living with "
        "an adult tax-unit head or spouse in the same SPM unit is a proxy. So is a "
        "minor living there who heads their own return. "
        "Set this directly for other qualifying caretakers or to correct the proxy."
    )

    def formula(person, period):
        year = period.this_year
        first_parent, second_parent = co_resident_parent_indices(person, year)
        has_parent = (first_parent >= 0) | (second_parent >= 0)

        # Require a co-resident filer in the child's SPM unit.
        minor = person("age_in_month", period) < 18
        adult_filer = person("is_tax_unit_head_or_spouse", year) & ~minor
        related_dependent = person("is_tax_unit_dependent", year) & person(
            "is_related_to_head_or_spouse", year
        )
        # A teenager with a job can file a return and still live with a parent.
        minor_filer = minor & person("is_tax_unit_head", year)
        proxy = (related_dependent | minor_filer) & person.spm_unit.any(adult_filer)
        return has_parent | proxy
