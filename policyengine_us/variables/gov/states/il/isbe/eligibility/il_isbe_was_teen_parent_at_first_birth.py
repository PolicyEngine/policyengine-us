from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
    unlinked_parent,
)


class il_isbe_was_teen_parent_at_first_birth(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Parent was a teen at birth of first child"
    definition_period = YEAR
    reference = (
        "https://www.isbe.net/Documents/Prevention-Initiative-Eligibility-Form.pdf#page=3",
        "https://www.isbe.net/Documents/pdg-eg-grant-enrollment-form.pdf#page=2",
    )
    defined_for = StateCode.IL

    # Match the first modeled threshold year. ISBE does not specify the
    # start date or the under-20 proxy borrowed from IDHS Teen Parent Services.
    def formula_2015(spm_unit, period, parameters):
        person = spm_unit.members
        age = person("age", period)

        # A linked firstborn can be an adult, and their parent can be a dependent.
        oldest_linked_child_age = np.full_like(age, -np.inf)
        for parent_indices in co_resident_parent_indices(person, period):
            children = np.flatnonzero(parent_indices >= 0)
            parents = parent_indices[children]
            # A stepchild older than the parent cannot establish a birth age.
            valid = age[children] <= age[parents]
            np.maximum.at(oldest_linked_child_age, parents[valid], age[children[valid]])

        # Estimate only for minors without IDs. A different child's missing
        # or nonresident parent does not settle this child's parentage.
        filer = person("is_tax_unit_head_or_spouse", period)
        unlinked_child = (
            person("is_child", period) & ~filer & ~has_parent_ids(person, period)
        )
        proxy_age = spm_unit.max(where(unlinked_child, age, -np.inf))

        # Never assign a child without IDs to both filers. Among several
        # candidate filers, use the oldest tax unit head's age.
        candidate = where(
            spm_unit.project(spm_unit.any(person("is_parent", period))),
            unlinked_parent(person, period),
            filer,
        )
        is_head = person("is_tax_unit_head", period)
        possible = candidate & filer
        several = spm_unit.project(spm_unit.sum(possible) > 1)
        oldest_head = spm_unit.project(
            spm_unit.max(where(possible & is_head, age, -np.inf))
        )
        use_proxy = possible & (~several | (is_head & (age == oldest_head)))
        oldest_child_age = max_(
            oldest_linked_child_age,
            where(use_proxy, spm_unit.project(proxy_age), -np.inf),
        )
        # The interview covers firstborns living elsewhere and supersedes links.
        reported = person("il_isbe_reported_age_at_first_birth", period)
        age_at_first_birth = where(reported >= 0, reported, age - oldest_child_age)
        p = parameters(period).gov.states.il.isbe.age_threshold
        return spm_unit.any(
            (age_at_first_birth >= 0) & (age_at_first_birth < p.teen_parent)
        )
