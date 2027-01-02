from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    child_of_listed_partner_and_filer,
    shares_claimed_children,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_parent_indices,
)
from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
    in_law_rule,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    group_member_indices,
    has_parent_ids,
    possible_parent,
)


class medicaid_tax_dependent_exception_living_with_both_parents(Variable):
    value_type = bool
    entity = Person
    label = "Medicaid MAGI tax-dependent exception for a child living with both parents"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(f)(2)(ii)"
    )

    def formula(person, period, parameters):
        claimed_child = (
            person("is_tax_unit_dependent", period)
            & person("medicaid_non_filer_child_age_eligible", period)
            & person("medicaid_claimed_by_parent_in_tax_unit", period)
        )
        # For a child without ids, the family and tax unit proxies count only
        # parents some of whose children no parent id names. A child count
        # still identifies a parent when another home supplies is_parent.
        # A filer who claims the child's spouse on another
        # return is that spouse's parent, not the child's (in_law_rule).
        parent = possible_parent(person, period)
        is_in_law = in_law_rule(person, period)
        own_index = np.arange(person.count)
        family_parents = np.zeros(person.count, dtype=int)
        for member in group_member_indices(person.family):
            family_parents += (
                (member >= 0) & parent[member] & ~is_in_law(member, own_index)
            )
        age = person("age", period)
        head = person("is_tax_unit_head", period)
        filer_age = person.tax_unit.max(head * age)
        shared = shares_claimed_children(person, period, claimed_child)
        listed_partner = person("medicaid_listed_claim_fails", period) & (
            (np.abs(filer_age - age) < PARENT_AGE_GAP) | shared
        )
        proxy = (family_parents > 1) & (
            person.tax_unit.sum(parent & ~listed_partner) == 1
        )
        own_ids = has_parent_ids(person, period)
        if not np.any(own_ids):
            return claimed_child & proxy

        # Living with both parents requires both to resolve in the household.
        # 42 CFR 435.603(b) counts step parents, so a lone named parent's
        # established co-resident spouse is the other parent.
        first, second = medicaid_parent_indices(person, period)
        two_parents = (first >= 0) & (second >= 0)
        spouse = person("is_tax_unit_spouse", period)
        tax_unit = person.tax_unit.reference_entity.members_entity_id
        filing_status = person.tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        parents_file_jointly = (
            (tax_unit[first] == tax_unit[second])
            & ((head[first] & spouse[second]) | (spouse[first] & head[second]))
            & joint[first]
            & person.tax_unit("medicaid_expects_to_file", period)[first]
        )
        # A listed parent can claim the child on their own return even
        # though the original return named neither parent as its filer.
        listed_claim = person("medicaid_claimed_by_listed_parent", period)
        # A known claiming tax unit elsewhere claims the child by a parent when
        # a co-resident parent is its head or spouse.
        tax_unit_id = person.tax_unit("tax_unit_id", period)
        claiming_tax_unit_id = person("medicaid_claiming_tax_unit_id", period)
        head_or_spouse = head | spouse
        claimed_elsewhere = person("medicaid_has_known_claiming_tax_unit", period) & (
            claiming_tax_unit_id != tax_unit_id
        )
        claimed_elsewhere_by_parent = claimed_elsewhere & (
            (
                (first >= 0)
                & head_or_spouse[first]
                & (tax_unit_id[first] == claiming_tax_unit_id)
            )
            | (
                (second >= 0)
                & head_or_spouse[second]
                & (tax_unit_id[second] == claiming_tax_unit_id)
            )
        )
        linked = (
            (
                claimed_child
                | (
                    person("medicaid_non_filer_child_age_eligible", period)
                    & (claimed_elsewhere_by_parent | listed_claim)
                )
            )
            & two_parents
            & ~parents_file_jointly
        )
        linked |= claimed_child & child_of_listed_partner_and_filer(person, period)
        return where(own_ids, linked, claimed_child & proxy)
