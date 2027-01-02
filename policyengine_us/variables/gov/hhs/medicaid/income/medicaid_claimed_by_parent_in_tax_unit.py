from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    child_of_listed_partner_and_filer,
    medicaid_known_claim_by_named_parent,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_step_parent_index,
)
from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
    claimed_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    tax_unit_parent_indices,
    unlinked_parent,
)


class medicaid_claimed_by_parent_in_tax_unit(Variable):
    value_type = bool
    entity = Person
    label = (
        "Claimed by a parent in the current tax unit for Medicaid MAGI household rules"
    )
    definition_period = YEAR
    documentation = (
        "For spouses listed as dependents on different returns in one home, "
        "a married dependent under 19 keeps the parent's household whether "
        "or not the parent files. From age 19 the parent must expect to file."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.603#f_2"

    def formula(person, period, parameters):
        # In tax-unit-only inputs, child dependents are usually the filer's
        # children even when parent-child links are not provided. A filer is
        # the presumed parent of a dependent without ids only when some of the
        # filer's children are named by no parent id; without links this is
        # is_parent.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # Under (f)(2)(i), a reported relationship can rebut the presumption
        # that the filer claims their child. Age alone cannot.
        has_parent_filer_in_tax_unit = (
            person.tax_unit.any(unlinked_parent(person, period) & head_or_spouse)
            & person("is_related_to_head_or_spouse", period)
            & ~person("is_parent_of_filer_or_spouse", period)
        )
        # The partner of a filer isn't the filer's child, in full-time study or not.
        household_head = head_or_spouse & person("is_household_head", period)
        home = person.household.reference_entity.members_entity_id
        partner_of_filer = np.zeros(person.count, dtype=bool)
        for filer in group_member_indices(person.tax_unit):
            partner_of_filer |= (
                (filer >= 0) & household_head[filer] & (home[filer] == home)
            )
        partner_of_filer &= person("is_unmarried_partner_of_household_head", period)
        # When two returns each claim one spouse of a married couple, a filer at
        # least PARENT_AGE_GAP years older is the presumed parent of the spouse
        # they claim, even of one of 19 or older (in_law_rule). If a filer of
        # either return shows as a parent, by a child count or an id, the home
        # entered its parents, and only the rule above applies.
        spouse = claimed_spouse_index(person, period)
        shows_parent = person.tax_unit.any(head_or_spouse & person("is_parent", period))
        age = person("age", period)
        years_older = person.tax_unit.max(where(head_or_spouse, age, 0)) - age
        claims_one_spouse = (
            (spouse >= 0)
            & ~shows_parent
            & ~shows_parent[spouse]
            & (years_older >= PARENT_AGE_GAP)
        )
        # A filer whom the ids of the dependent's spouse name is the spouse's
        # parent, not the dependent's.
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        claimed_by_in_law = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, period):
            in_law = where(spouse >= 0, parent[spouse], -1)
            claimed_by_in_law |= (
                (in_law >= 0) & head_or_spouse[in_law] & (tax_unit[in_law] == tax_unit)
            )
        # A parent link cannot establish a claim that fails the tax rules.
        dependent = person("is_tax_unit_dependent", period) & ~person(
            "medicaid_listed_claim_fails", period
        )
        # Under 19 the resident parent counts either way (435.603(f)(3)(iii)).
        # New York's student extension does not extend this filing exception.
        if period.start.year >= FIRST_MODELED_YEAR:
            limit = parameters(period).gov.hhs.medicaid.household.child_age_limit
            dependent = dependent & (
                (spouse < 0)
                | (age < limit.non_student)
                | person.tax_unit("medicaid_expects_to_file", period)
            )
        inferred_parent = (
            ~claimed_by_in_law
            & ~partner_of_filer
            & (
                person("is_qualifying_child_dependent", period)
                | has_parent_filer_in_tax_unit
                | claims_one_spouse
            )
        )
        # A dependent's own ids name their parents. Parenthood does not depend
        # on residence, so resolve the ids among the members of the claiming
        # tax unit, wherever each lives, and require a parent to be the head
        # or spouse of that unit. The claiming unit is the dependent's own
        # unless a known claiming tax unit elsewhere claims them.
        first, second = tax_unit_parent_indices(person, period)
        linked_parent = ((first >= 0) & head_or_spouse[first]) | (
            (second >= 0) & head_or_spouse[second]
        )
        claimed_elsewhere, claimed_elsewhere_by_parent = (
            medicaid_known_claim_by_named_parent(person, period)
        )
        # 42 CFR 435.603(b) counts step parents: a lone named co-resident
        # parent's established co-resident spouse is a parent too, so their
        # claim is a parent's claim.
        step = medicaid_step_parent_index(person, period)
        tax_unit_id = person.tax_unit("tax_unit_id", period)
        claiming_tax_unit_id = person("medicaid_claiming_tax_unit_id", period)
        step_claims = (step >= 0) & head_or_spouse[step]
        linked_parent = where(
            claimed_elsewhere,
            claimed_elsewhere_by_parent
            | (step_claims & (tax_unit_id[step] == claiming_tax_unit_id)),
            linked_parent
            | (step_claims & (tax_unit[step] == tax_unit))
            | child_of_listed_partner_and_filer(person, period),
        )
        return dependent & where(
            has_parent_ids(person, period), linked_parent, inferred_parent
        )
