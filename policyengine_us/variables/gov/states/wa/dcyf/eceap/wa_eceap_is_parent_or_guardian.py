import numpy as np

from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class wa_eceap_is_parent_or_guardian(Variable):
    value_type = bool
    entity = Person
    label = "Parent or guardian of a Washington ECEAP applicant"
    definition_period = YEAR
    defined_for = StateCode.WA
    documentation = (
        "When supplying this input directly, identify all parents and guardians "
        "for the application. The default uses parent IDs where available and "
        "the tax unit head and spouse for children without parent IDs."
    )
    reference = (
        "https://www.dcyf.wa.gov/sites/default/files/pdf/eceap/2025-26-ECEAP-Performance-Standards.pdf#page=48",
        "https://www.dcyf.wa.gov/sites/default/files/forms/05-006.pdf#page=8",
    )

    def formula(person, period, parameters):
        # The shared income formula serves Birth to Three and preschool ages.
        applicant_age = person("age", period) < 6
        unit = person.spm_unit.reference_entity.members_entity_id
        linked_parent = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, period):
            in_family = applicant_age & (parent >= 0) & (unit[parent] == unit)
            linked_parent[parent[in_family]] = True

        applicant_without_ids = applicant_age & ~has_parent_ids(person, period)
        claimant = (
            ~applicant_age
            & person("is_tax_unit_head_or_spouse", period)
            & person.tax_unit.any(applicant_without_ids)
        )
        return linked_parent | claimant
