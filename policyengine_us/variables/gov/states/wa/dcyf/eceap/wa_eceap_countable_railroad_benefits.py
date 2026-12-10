from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    linked_child_count,
    unlinked_parent,
)


class wa_eceap_countable_railroad_benefits(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Railroad benefits counted by Washington ECEAP"
    defined_for = StateCode.WA
    reference = "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2021-22ECEAP-PerfStandards-Training.pdf#page=44"
    documentation = (
        "Annual railroad benefits of an ECEAP child's parent or guardian. "
        "Supply this amount directly when a legal guardianship or placement "
        "exception differs from the household relationships in the model."
    )

    def formula(person, period, parameters):
        child = (
            person("wa_eceap_age_eligible", period)
            | person("wa_birth_to_three_eceap_age_eligible", period)
        ) & ~person("is_in_foster_care", period)
        has_child = linked_child_count(person, period, child) > 0
        tax_unit_has_unlinked_child = (
            person.tax_unit.sum(child & ~has_parent_ids(person, period)) > 0
        )
        # Without links, use inferred caregivers in the child's tax unit.
        inferred_caregiver = (
            (
                unlinked_parent(person, period)
                | person("is_tax_unit_head_or_spouse", period)
            )
            & ~child
            & ~person("is_parent_of_filer_or_spouse", period)
        )
        parent_or_guardian = has_child | (
            tax_unit_has_unlinked_child & inferred_caregiver
        )
        return where(parent_or_guardian, person("railroad_benefits", period), 0)
