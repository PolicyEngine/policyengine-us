from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class or_erdc_filing_group_id(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    label = "Oregon ERDC filing group number within the SPM unit"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0015"
    )

    def formula(person, period, parameters):
        year = period.this_year
        unit = person.spm_unit
        entered = person("or_erdc_filing_group_override", period)
        child = person("or_erdc_filing_group_child", period)
        care = person("or_erdc_eligible_child", period) & (entered != 0)
        billed = care & (person("pre_subsidy_childcare_expenses", period) > 0)
        # Without reported charges, use potential applicants for the
        # stand-alone income and copay tests.
        applicant = where(unit.any(billed), billed, care)
        rows = np.arange(person.count)
        units = unit.reference_entity.members_entity_id
        first, second = co_resident_parent_indices(person, year)
        # OAR 414-175-0015(2)-(3). In the absence of parent links use
        # the child's tax head as applicant. Marital units link spouses
        # even across returns. Other children follow the same links.
        head = person("is_tax_unit_head", year)
        tax_head = person.tax_unit.max(where(head, rows, -1)).astype(int)
        primary = where((first < 0) & (second < 0), tax_head, first)
        spouse = person.marital_unit.min(rows).astype(int)
        links = []
        for target, applies in (
            (primary, child),
            (second, child),
            (spouse, ~child & (person.marital_unit.nb_persons() == 2)),
        ):
            valid = (
                applies
                & (target >= 0)
                & (units == units[target])
                & (entered != 0)
                & (entered[target] != 0)
            )
            links.append((rows[valid], target[valid]))

        # Propagate the first applying child's row through each connected
        # family. A child shared by two parents joins their groups.
        group = where(applicant, rows, person.count)
        while True:
            previous = group.copy()
            for left, right in links:
                np.minimum.at(group, left, group[right])
                np.minimum.at(group, right, group[left])
            if np.array_equal(previous, group):
                break
        # Rank distinct applications locally so other homes cannot affect
        # either the inferred numbers or an explicit membership input.
        rank = np.zeros(person.count, dtype=int)
        remaining = group < person.count
        number = 0
        while remaining.any():
            number += 1
            next_group = unit.min(where(remaining, group, person.count))
            selected = remaining & (group == next_group)
            rank[selected] = number
            remaining = remaining & ~selected
        inferred = where(unit.any(care), rank, 1)
        return where(entered >= 0, entered, inferred)
