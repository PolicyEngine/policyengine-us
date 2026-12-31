from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP as INFERRED_SPOUSE_GAP,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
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
        return parent, person.filled_array(False), person.filled_array(False)

    # Data arrays and subsequent replacements answer for every row. In a
    # situation, Core fills omitted rows with False (as in MA CCFA own_entry).
    situation = getattr(simulation, "situation_input", None) or getattr(
        simulation, "_ltss_builder_input", None
    )
    rows = (situation or {}).get("people") or {}
    replacements = getattr(holder, "_ltss_set_inputs", None) or ()
    if not rows or person.count % len(rows) or (branch, year) in replacements:
        return parent, ~parent, parent

    default = getattr(simulation, "_ltss_builder_default_period", None) or year
    answered = []
    for row in rows.values():
        entry = (row or {}).get("is_parent")
        if not isinstance(entry, dict):
            entry = {to_period(default).this_year: entry}
        answered.append(
            any(to_period(k) == year for k, v in entry.items() if v is not None)
        )
    entered = np.resize(answered, person.count)
    calculated = (person("own_children_in_household", year) > 0) | (
        linked_child_count(person, year) > 0
    )
    return parent | (~entered & calculated), entered & ~parent, entered & parent


def share_parent(first, second, other, member=slice(None)):
    """Compare IDs even when the shared parent lives elsewhere."""
    return (other >= 0) & (
        (
            (first[member] != 0)
            & ((first[member] == first[other]) | (first[member] == second[other]))
        )
        | (
            (second[member] != 0)
            & ((second[member] == first[other]) | (second[member] == second[other]))
        )
    )


def qualifying_claim(person, period, parent, first, second):
    year = period.this_year
    child = person("wa_wccc_eligible_child", period)
    open_slot = (first == 0) | (second == 0)
    # Use this child's link first. Without one, only a single parent whose
    # count covers every child without a link provides unambiguous evidence.
    # An is_parent answer without a count shows one child.
    unit = person.spm_unit
    count = max_(person("own_children_in_household", year), 1)
    # The age itself: another home's is_child entry stores false for this one.
    minor = child | (person("age", year) < 18)
    unlinked = unit.sum(minor & (first == 0) & (second == 0))
    remaining = parent & (count - linked_child_count(person, year) >= unlinked)
    sole_parent = where(
        unit.sum(remaining) == 1,
        unit.max(where(remaining, np.arange(person.count), -1)),
        -1,
    ).astype(int)
    one, two = co_resident_parent_indices(person, year)
    other = where((first == 0) & (second == 0), sole_parent, max_(one, two))
    # A different child on the same return can support a claim even if
    # this one's parent is a sibling. Age cannot rule out adoption.
    claim = person.filled_array(False)
    for member in group_member_indices(person.tax_unit):
        claim |= (
            (member >= 0)
            & child[member]
            & open_slot[member]
            & ~share_parent(first, second, other[member])
        )
    return person("is_tax_unit_head", year) & claim


def entered_spouse(person, year):
    spouse = person("ssi_co_resident_spouse_index", year)
    married = (person.marital_unit.nb_persons() == 2) & ~person.marital_unit(
        "is_couple_inferred_from_ages", year
    )
    return where(married, spouse, -1)


def other_adult_income(person, period, parameters, parent, spouse, age):
    """Relative income still counts toward the family's ordinary limit."""
    year = period.this_year
    unit = person.spm_unit
    one_parent = unit.sum(parent) == 1
    family = one_parent & (parent | ((spouse >= 0) & parent[spouse]))
    other = (age >= 18) & ~family
    income = person.filled_array(False)
    for source in parameters(period).gov.states.wa.dcyf.wccc.sources:
        income |= person(source, year).astype(np.float64).round(2) != 0
    return unit.any(other & income)


class wa_wccc_high_school_parent(Variable):
    value_type = bool
    entity = Person
    label = "Parent attending high school or qualifying equivalency training for Washington WCCC"
    definition_period = MONTH
    defined_for = StateCode.WA
    documentation = (
        "Count known parents, their co-resident spouses and plausible parents "
        "claiming an eligible child. Enter both parent IDs on the child or "
        "the student's own_children_in_household to resolve an uncertain "
        "relationship. The statutory copayment waiver requires a student "
        "parent tied to each child in care."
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
        parent, denied, confirmed = reported_parent_status(person, year)
        # Reconstruct the original formula for this unit alone. If one
        # person answered, blank answers in that unit defaulted to false.
        unit = person.spm_unit
        original = where(unit.any(denied | confirmed), confirmed, parent)
        age = person("age", year)
        filer = person("is_tax_unit_head_or_spouse", year)
        prior = original | (~unit.any(original) & filer)
        # Impute high school from K-12 attendance starting at typical ninth
        # grade age. This is not a statutory minimum. Callers can supply
        # wa_wccc_high_school_parent directly when actual status is known.
        typical_ninth_grade_age = 14
        k12 = person("is_in_k12_school", year)
        secondary = person("is_in_secondary_school", year)
        high_school = k12 & ((age >= typical_ninth_grade_age) | secondary)
        if period.start.year < FIRST_MODELED_YEAR:
            # Child eligibility and equivalency age limits are unavailable.
            return prior & high_school
        # WAC 110-15-0015(1)(a) covers a single parent and their children.
        # The 15-year safeguard for age-based pairing is not a legal limit.
        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        spouse = person("ssi_co_resident_spouse_index", year)
        close_in_age = age[spouse] - age < INFERRED_SPOUSE_GAP
        prior |= (spouse >= 0) & original[spouse] & close_in_age
        child = person("wa_wccc_eligible_child", period)
        prior |= person("is_tax_unit_head", year) & person.tax_unit.any(
            child & ((first == 0) | (second == 0))
        )
        equivalency = ~k12 & secondary & (age <= p.equivalency_age_limit)
        student = high_school | equivalency
        if not parameters(
            period
        ).gov.states.wa.dcyf.wccc.copay.equivalency_waiver_applies:
            return prior & student

        established = entered_spouse(person, year)
        spouse_of_parent = (
            (spouse >= 0)
            & parent[spouse]
            & ~share_parent(first, second, spouse)
            & ((established >= 0) | close_in_age)
        )
        # WAC 110-15-0003 counts a stepparent, who may answer that the child
        # isn't theirs.
        denied = denied & ~(spouse_of_parent & (established >= 0))
        claiming_head = qualifying_claim(person, period, parent, first, second)
        fallback = ~unit.any(parent) & filer
        caregiver = parent | (~denied & (fallback | spouse_of_parent | claiming_head))
        if np.any(student & prior & ~caregiver):
            # A link to an older child alone does not make that child's
            # parent the earner responsible for the child in care.
            linked = linked_child_count(person, year)
            count = max_(
                person("own_children_in_household", year), confirmed.astype(int)
            )
            known = (linked_child_count(person, year, child) > 0) | (
                unit.any(child & ((first == 0) | (second == 0))) & (count > linked)
            )
            caregiver |= prior & other_adult_income(
                person, period, parameters, known, established, age
            )
        return caregiver & student
