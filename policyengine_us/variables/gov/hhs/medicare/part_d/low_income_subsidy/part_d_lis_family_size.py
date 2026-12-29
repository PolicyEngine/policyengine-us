from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)


class part_d_lis_family_size(Variable):
    value_type = int
    entity = Person
    label = "Medicare Part D low-income subsidy family size"
    documentation = (
        "The person, a spouse living with them, and relatives living with "
        "them who depend on the person or spouse for at least half of their "
        "support. Tax dependents on either spouse's return approximate "
        "support. A related dependent who lives apart from the head of the "
        "return counts for the head's spouse who lives with them, whether "
        "the spouses file jointly or separately; a two-person marital unit "
        "links spouses on separate returns. Identified nonrelatives and "
        "dependents living with neither the head nor that spouse are "
        "excluded. Known exclusions reduce an entered dependent count to "
        "no less than zero. Unlisted dependents remain with the filer. "
        "To override the estimate, supply the family size for everyone in "
        "the simulation. Core fills omitted entries with zero."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-B/part-423/subpart-P/section-423.772",
        "https://secure.ssa.gov/poms.nsf/lnx/0603020055",
    )

    def formula(person, period, parameters):
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        dependent = person("is_tax_unit_dependent", period)
        related = person("is_related_to_head_or_spouse", period)
        household = person.household.reference_entity.members_entity_id
        unique_head = person.tax_unit.sum(head) == 1
        head_home = person.tax_unit.sum(where(head, household, 0))
        # Assign each dependent once, even on a joint return. Keep any
        # unitemized dependent count with the head of the return.
        dependents = person.tax_unit("tax_unit_dependents", period)
        away = dependent & unique_head & (household != head_home)
        excluded = away | (dependent & ~related)
        supported = where(
            head & unique_head, max_(0, dependents - person.tax_unit.sum(excluded)), 0
        )
        # A related dependent away from the head counts for the head's
        # spouse who lives with them: the spouse on a joint return, or else
        # the head's two-person marital unit partner on another return.
        row = np.arange(person.count)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        couple = person.marital_unit.nb_persons() == 2
        partner = where(couple, person.marital_unit.sum(row) - row, row).astype(int)
        separate_partner = where(tax_unit[partner] != tax_unit, partner, -1)
        spouse_count = person.tax_unit.sum(spouse)
        head_spouse = where(
            spouse_count == 1,
            person.tax_unit.sum(where(spouse, row, 0)),
            person.tax_unit.sum(where(head, separate_partner, 0)),
        ).astype(int)
        # A missing head or spouse must never identify the first person.
        candidates = away & related & (spouse_count <= 1) & (head_spouse >= 0)
        recipient = head_spouse[candidates]
        at_home = household[recipient] == household[candidates]
        supported = supported + np.bincount(recipient[at_home], minlength=person.count)
        size = _ssi_couple_total(person, period, 1 + supported)
        return size.astype(int)
