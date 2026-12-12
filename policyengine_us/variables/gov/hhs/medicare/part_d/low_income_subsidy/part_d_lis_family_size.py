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
        "different household from the filer are excluded. A reported "
        "family size can capture supported relatives outside the tax "
        "return and other differences from the application."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/chapter-IV/subchapter-B/part-423/subpart-P/section-423.772",
        "https://secure.ssa.gov/poms.nsf/lnx/0603020055",
    )

    def formula(person, period, parameters):
        # Each tax unit's dependents count once, through the unit's head: on a
        # joint return the couple has one head, and spouses who file
        # separately each head their own return.
        head = person("is_tax_unit_head", period)
        dependents = person.tax_unit("tax_unit_dependents", period)
        # Household membership identifies residence independently of tax filing.
        household = person.household.reference_entity.members_entity_id
        filer_household = person.tax_unit.sum(where(head, household, 0))
        dependent = person("is_tax_unit_dependent", period)
        related = person("is_related_to_head_or_spouse", period)
        excluded = dependent & ((household != filer_household) | ~related)
        # Keep any reported dependent count without individual member details.
        supported = max_(0, dependents - person.tax_unit.sum(excluded))
        size = _ssi_couple_total(person, period, 1 + where(head, supported, 0))
        return size.astype(int)
