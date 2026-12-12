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
        "support. Identified nonrelatives and dependents belonging to a "
        "different household from both filers are excluded. A reported "
        "family size can capture supported relatives outside the tax "
        "return and other differences from the application."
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
        head_home = person.tax_unit.sum(where(head, household, 0))
        # Assign each dependent once, even on a joint return. Keep any
        # unitemized dependent count with the head of the return.
        dependents = person.tax_unit("tax_unit_dependents", period)
        excluded = dependent & ((household != head_home) | ~related)
        supported = where(head, max_(0, dependents - person.tax_unit.sum(excluded)), 0)
        apart = spouse & (household != head_home)
        if apart.any():
            spouse_home = person.tax_unit.sum(where(apart, household, 0))
            with_spouse = dependent & related & (household == spouse_home)
            supported = where(apart, person.tax_unit.sum(with_spouse), supported)
        size = _ssi_couple_total(person, period, 1 + supported)
        return size.astype(int)
