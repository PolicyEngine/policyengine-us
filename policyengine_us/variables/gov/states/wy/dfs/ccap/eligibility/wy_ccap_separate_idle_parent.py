from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.wy.dfs.ccap.eligibility.wy_ccap_activity_eligible import (
    _idle_adults,
    _possible_children,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class wy_ccap_separate_idle_parent(Variable):
    value_type = bool
    entity = Person
    label = "Idle parent in a separate Wyoming child care assistance family"
    definition_period = MONTH
    defined_for = StateCode.WY
    reference = "https://dfs.wyo.gov/about/policy-manuals/child-care-subsidy-policy-manual/"  # §§505.B, 701.C

    def formula(person, period, parameters):
        year = period.this_year
        count = "own_children_in_household"
        entered = reported(person, count, year)
        named = entered & (person(count, year) > 0)
        if not np.any(named):
            return named
        # §505.B: linked children must account for each supplied count.
        # A common child joins the families, even outside care.
        remaining = person(count, year) - linked_child_count(person, year)
        named &= remaining == 0
        in_care = (
            person("wy_ccap_eligible_child", period)
            & ~person("is_in_foster_care", period)
            & (person("childcare_attending_days_per_month", year) > 0)
        )
        unit = person.spm_unit
        units = unit.reference_entity.members_entity_id
        first, last = co_resident_parent_indices(person, year)
        parents = np.zeros(person.count, dtype=bool)
        for row in (first, last):
            local = (row >= 0) & (units[row] == units)
            parents[row[local & in_care]] = True
        shared = (
            (first >= 0)
            & (last >= 0)
            & (units[first] == units)
            & (units[last] == units)
        )
        hours = person("weekly_hours_worked_before_lsr", year)
        # A blank worker count cannot rule out a shared child unless
        # every child in care already names two parents (§505.B).
        possible, attending, overlaps, full = _possible_children(
            person, year, in_care, (first, last), units
        )
        settled = parents & (named | (~entered & ~unit.any(in_care & ~full)))
        # Occupied slots can leave only the worker's child unidentified.
        # Inferring a link to another resident's child would join the families.
        inferred = entered & attending & (remaining == possible) & ~overlaps
        worker = (
            (settled | inferred)
            & person("is_tax_unit_head_or_spouse", year)
            & (hours > 0)
        )
        separate = parents & named & ~worker & unit.any(worker) & ~unit.any(shared)
        if not np.any(separate):
            return separate
        # Ch. 1 §8(e)(i)(C)-(D) requires the worker's spouse to participate.
        # A default marital unit can contain the entire household.
        head = person("is_tax_unit_head", year)
        spouse = person("is_tax_unit_spouse", year)
        married = (
            (spouse & person.tax_unit.any(worker & head))
            | (head & person.tax_unit.any(worker & spouse))
            | (
                (person.marital_unit.nb_persons() == 2)
                & person.marital_unit.any(worker)
            )
        )
        return (
            separate
            & ~married
            & _idle_adults(unit.reference_entity, period, hours)
            & ~unit("is_tanf_enrolled", period)
            & ~unit("meets_ccdf_activity_test", year)
        )


def payable_days(person, period):
    """Exclude the separate idle parent's days from both payment and copay."""
    days = person("childcare_attending_days_per_month", period.this_year)
    idle = person("wy_ccap_separate_idle_parent", period)
    if not np.any(idle):
        return days
    units = person.spm_unit.reference_entity.members_entity_id
    for row in co_resident_parent_indices(person, period.this_year):
        days = where((row >= 0) & (units[row] == units) & idle[row], 0, days)
    return days
