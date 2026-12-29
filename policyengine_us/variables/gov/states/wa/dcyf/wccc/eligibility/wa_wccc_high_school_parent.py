from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP as INFERRED_SPOUSE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


def reported_parent_status(person, year):
    """An annual answer belongs only to the person who supplied it."""
    simulation = person.simulation
    parent = person("is_parent", year)
    holder = simulation.get_holder("is_parent")
    branch = simulation.branch_name
    if year not in holder.get_input_periods(branch):
        return parent, person.filled_array(False)

    # Data arrays and subsequent replacements answer for every row. In a
    # situation, Core fills omitted rows with False (as in MA CCFA own_entry).
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people") or {}
    replacements = getattr(holder, "_ltss_set_inputs", None) or ()
    if not rows or person.count % len(rows) or (branch, year) in replacements:
        return parent, ~parent

    default = getattr(simulation, "_ltss_builder_default_period", None) or year
    answered = []
    for row in rows.values():
        entry = (row or {}).get("is_parent")
        if not isinstance(entry, dict):
            entry = {default: entry}
        answered.append(
            any(to_period(k) == year for k, v in entry.items() if v is not None)
        )
    entered = np.resize(answered, person.count)
    calculated = (person("own_children_in_household", year) > 0) | (
        linked_child_count(person, year) > 0
    )
    return parent | (~entered & calculated), entered & ~parent


def share_parent(first, second, other):
    """Compare IDs even when the shared parent lives elsewhere."""
    return (other >= 0) & (
        ((first != 0) & ((first == first[other]) | (first == second[other])))
        | ((second != 0) & ((second == first[other]) | (second == second[other])))
    )


def qualifying_claim(person, period, parent, age, first, second):
    year = period.this_year
    child = person("wa_wccc_eligible_child", period)
    open_slot = (first == 0) | (second == 0)
    # Use this child's link first. Without one, only a single parent with
    # a child still unaccounted for provides unambiguous evidence.
    linked = linked_child_count(person, year)
    remaining = parent & (
        (linked == 0) | (person("own_children_in_household", year) > linked)
    )
    unit = person.spm_unit
    sole_parent = where(
        unit.sum(remaining) == 1,
        unit.max(where(remaining, np.arange(person.count), -1)),
        -1,
    ).astype(int)
    one, two = co_resident_parent_indices(person, year)
    other = where((first == 0) & (second == 0), sole_parent, max_(one, two))
    # The age gap is an inference aid only. A different child on the same
    # return can support a claim even if this one's parent is a sibling.
    claim = person.filled_array(False)
    for member in group_member_indices(person.tax_unit):
        claim |= (
            (member >= 0)
            & child[member]
            & open_slot[member]
            & (age - age[member] >= PARENT_AGE_GAP)
            & ~share_parent(first, second, other[member])
        )
    return person("is_tax_unit_head", year) & claim


class wa_wccc_high_school_parent(Variable):
    value_type = bool
    entity = Person
    label = "Parent attending high school or qualifying equivalency training for Washington WCCC"
    definition_period = MONTH
    defined_for = StateCode.WA
    documentation = (
        "Count known parents, their co-resident spouses and plausible parents "
        "claiming an eligible child. Two parent IDs settle the claim but can "
        "still leave an inferred spouse. Tax roles distinguish siblings on one "
        "return. With missing relationships a relative can still look like a "
        "spouse or a parent claiming the child. When the SPM unit has no known "
        "parent, count tax heads and spouses too. For an otherwise unidentified "
        "parent, such as an unmarried father in school, enter the pupil's "
        "own_children_in_household or the child's second parent ID. Name both "
        "parents to distinguish an aunt, uncle or grown sibling claiming the child."
    )
    reference = (
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.814",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0003",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0015",
        "https://www.law.cornell.edu/cfr/text/45/98.2",
        "https://www.law.cornell.edu/uscode/text/26/152#c_4_C",
    )

    def formula(person, period, parameters):
        year = period.this_year
        p = parameters(period).gov.states.wa.dcyf.wccc.eligibility.income
        parent, denied = reported_parent_status(person, year)
        age = person("age", year)
        fallback = ~person.spm_unit.any(parent) & person(
            "is_tax_unit_head_or_spouse", year
        )
        caregiver = parent | fallback
        # Impute high school from K-12 attendance starting at typical ninth
        # grade age. This is not a statutory minimum. Callers can supply
        # wa_wccc_high_school_parent directly when actual status is known.
        typical_ninth_grade_age = 14
        k12 = person("is_in_k12_school", year)
        secondary = person("is_in_secondary_school", year)
        high_school = k12 & ((age >= typical_ninth_grade_age) | secondary)
        if period.start.year < FIRST_MODELED_YEAR:
            # Child eligibility and equivalency age limits are unavailable.
            return caregiver & high_school
        # WAC 110-15-0015(1)(a) covers a single parent and their children.
        # The 15-year safeguard for age-based pairing is not a legal limit.
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        spouse = person("ssi_co_resident_spouse_index", year)
        married = (person.marital_unit.nb_persons() == 2) & ~person.marital_unit(
            "is_couple_inferred_from_ages", year
        )
        spouse_of_parent = (
            (spouse >= 0)
            & parent[spouse]
            & ~share_parent(first, second, spouse)
            & (married | (age[spouse] - age < INFERRED_SPOUSE_GAP))
        )
        claiming_head = qualifying_claim(person, period, parent, age, first, second)
        caregiver = caregiver | (~denied & (spouse_of_parent | claiming_head))
        equivalency = ~k12 & secondary & (age <= p.equivalency_age_limit)
        return caregiver & (high_school | equivalency)
