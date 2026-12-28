from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)

# Even somebody only ten years younger may be a person's own child.
POSSIBLE_CHILD_AGE_GAP = 10


class dc_ccsp_caregiver(Variable):
    value_type = bool
    entity = Person
    label = "Caregiver for DC Child Care Subsidy Program activity and job search"
    definition_period = MONTH
    defined_for = StateCode.DC
    documentation = (
        "Use the co-resident parents in the same SPM unit whom the entries of "
        "the eligible children in care name, or of all eligible children if "
        "none has days of care. Include a named parent's spouse, also with a "
        "tax return of their own. Use own_children_in_household only if a "
        "child in care has fewer than two co-resident parents named. Take "
        "away the children who name that person. The remaining count shows a "
        "parent if it exceeds the number of other people at least 10 years "
        "younger outside care. If the full count covers everyone at least 15 "
        "years younger, the remaining count only has to exceed the number of "
        "other people that much younger outside care. The activity test and "
        "the waivers for teen and disabled parents cover the whole SPM unit, "
        "so the parent of one child in care decides for all of them. "
        "Enter a parent ID to resolve ambiguous relationships. "
        "Include dependents who meet the count test even without parent IDs. "
        "Also use tax heads and spouses when no parent is found in the child's "
        "household and SPM unit, even if a parent ID was entered. So without a "
        "parent ID a grandparent who heads the return is taken for the "
        "caregiver, and the grandparent's DC unemployment benefits count. "
        "Supply caregiver status directly for other arrangements such as "
        "guardianship."
    )
    # PDF pages 8-10, 14, 28
    reference = "https://osse.dc.gov/sites/default/files/dc/sites/osse/publication/attachments/DC%20Child%20Care%20Subsidy%20Program%20Policy%20Manual.pdf#page=8"

    def formula(person, period, parameters):
        proxy = person("is_tax_unit_head_or_spouse", period)
        # The child's age limits have no value before the first modeled year.
        if period.start.year < FIRST_MODELED_YEAR:
            return proxy

        # Only the parents of a child who attends care decide.
        child = person("dc_ccsp_eligible_child", period)
        days = person("childcare_attending_days_per_month", period.this_year)
        in_care = child & (days > 0)
        child = where(person.spm_unit.any(in_care), in_care, child)
        unit = person.spm_unit.reference_entity.members_entity_id
        linked = np.zeros(person.count, dtype=bool)
        found = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, period):
            matches = child & (parent >= 0) & (unit[parent] == unit)
            found |= matches
            linked[parent[matches]] = True

        use_proxy = ~person.spm_unit.any(child) | person.spm_unit.any(child & ~found)
        linked_couple = proxy & person.tax_unit.any(linked & proxy)
        # A spouse can file a return of their own.
        home = person.household.reference_entity.members_entity_id
        couple = person.marital_unit
        named_filer = linked & proxy
        spouse = (
            proxy
            & (couple.nb_persons() == 2)
            & (couple.max(where(named_filer, unit, -1)) == unit)
            & (couple.max(where(named_filer, home, -1)) == home)
        )
        by_count = _parent_by_count(person, period, child) & ~child
        return (
            linked
            | linked_couple
            | by_count
            | (~use_proxy & spouse & ~child)
            | (use_proxy & proxy)
        )


def _parent_by_count(person, period, child):
    # own_children_in_household also counts grown children, such as the mother
    # who lives with a grandparent. So the count shows a parent of the children
    # only if it covers everybody in the home who is young enough, or if nobody
    # outside care can explain it, as for the father of one of two children in care.
    year = period.this_year
    own_children = person("own_children_in_household", year)
    if not (own_children > 0).any():
        return np.zeros(person.count, dtype=bool)
    remaining = own_children - linked_child_count(person, period)
    first, second = co_resident_parent_indices(person, period)
    open_child = child & ((first < 0) | (second < 0))
    age = person("age", year)
    index = np.arange(person.count)
    unit = person.spm_unit.reference_entity.members_entity_id
    outside_care = np.zeros(person.count)
    possible_children = np.zeros(person.count)
    has_open_child = person.spm_unit.any(open_child)
    younger = np.zeros(person.count)
    for member in household_member_indices(person):
        gap = where(member >= 0, age - age[member], 0)
        younger += gap >= PARENT_AGE_GAP
        named = (first[member] == index) | (second[member] == index)
        in_care = child[member] & (unit[member] == unit)
        outside_care += (gap >= PARENT_AGE_GAP) & ~named & ~in_care
        possible_children += (gap >= POSSIBLE_CHILD_AGE_GAP) & ~named & ~in_care
    covers_everybody = (own_children >= younger) & (remaining > outside_care)
    return (covers_everybody | (remaining > possible_children)) & has_open_child
