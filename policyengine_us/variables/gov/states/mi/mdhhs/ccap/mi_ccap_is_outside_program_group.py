from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.eligibility.mi_ccap_child_income_waived import (
    _filing_apart,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


class mi_ccap_is_outside_program_group(Variable):
    value_type = bool
    entity = Person
    label = "Excluded from the Michigan CDC program group"
    definition_period = MONTH
    defined_for = StateCode.MI
    reference = (
        "https://mdhhs-pres-prod.michigan.gov/olmweb/ex/BP/Public/BEM/205.pdf#page=1"
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.mi.mdhhs.ccap.eligibility
        if not p.child_specific_payments:
            return np.zeros(person.count, dtype=bool)

        year = period.this_year
        age = person("age", year)
        in_care = person("mi_ccap_child_in_care", period)
        first, second = co_resident_parent_indices(person, year)
        own = person("own_children_in_household", year)
        linked = linked_child_count(person, year)
        unit = person.spm_unit

        # An 18-year-old sibling ages out. Keep a possible young parent
        # when every child in care is at least 15 years younger and none
        # names a parent in the home.
        older_sibling = (
            (age == 18)
            & person("is_tax_unit_dependent", year)
            & (own == 0)
            & (linked == 0)
            & unit.any(in_care & ((age > 18 - 15) | (first >= 0) | (second >= 0)))
        )

        # Trace links only within the SPM unit. Every minor and everyone
        # requesting care must have an identified adult parent there.
        unit_id = unit.reference_entity.members_entity_id
        child = (age < 18) | in_care
        has_parent = np.zeros(person.count, dtype=bool)
        parent = np.zeros(person.count, dtype=bool)
        group_parent = np.zeros(person.count, dtype=bool)
        links = []
        for index in (first, second):
            valid = (index >= 0) & (unit_id[index] == unit_id) & (age[index] >= 18)
            links.append((index, child & valid))
            has_parent |= valid
            parent[index[child & valid]] = True
            group_parent[index[in_care & valid]] = True
        # The other parent of a brother or sister under 18 belongs too.
        sibling = np.any(
            [valid & group_parent[index] for index, valid in links], axis=0
        )
        for index, valid in links:
            group_parent[index[sibling & valid]] = True

        # A parent or grown child of a group parent can still be needed
        # as a parent in their own right.
        relative = np.zeros(person.count, dtype=bool)
        for index in (first, second):
            same_unit = (index >= 0) & (unit_id[index] == unit_id)
            relative |= same_unit & parent[index]
            relative[index[parent & same_unit]] = True
        # So is a relative's grown child, such as the parent's brother or
        # sister, and the spouse of a relative who isn't needed as a parent,
        # unless only their ages suggest a couple.
        relative |= np.any(
            [
                (index >= 0) & (unit_id[index] == unit_id) & relative[index]
                for index in (first, second)
            ],
            axis=0,
        )
        couple = person.marital_unit
        inferred = couple("is_couple_inferred_from_ages", year)
        relative |= couple.any(relative & ~parent) & ~inferred
        outside_relative = (
            ~unit.any(child & ~has_parent) & ~parent & relative & (own <= linked)
        )

        # Without parent links, the head and spouse of the child's tax unit
        # stand for the parents. A group parent's spouse belongs too. Without
        # marital units, ages alone can pair someone with their own parent.
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        group_parent |= head_or_spouse & person.tax_unit.any(in_care & ~has_parent)
        couple_id = couple.reference_entity.members_entity_id
        names_partner = np.any(
            [
                (index >= 0) & (couple_id[index] == couple_id)
                for index in (first, second)
            ],
            axis=0,
        )
        # A shared parent in the unit identifies siblings when ages alone
        # paired the adults. Either parent slot can name that parent.
        row = np.arange(person.count)
        first_member = couple.value_from_first_person(row)
        shared_parent = np.any(
            [
                (index >= 0)
                & (unit_id[index] == unit_id)
                & ((index == first[first_member]) | (index == second[first_member]))
                for index in (first, second)
            ],
            axis=0,
        )
        siblings = inferred & couple.any(
            (row != first_member) & (unit_id == unit_id[first_member]) & shared_parent
        )
        belongs = group_parent | (
            couple.any(group_parent) & ~couple.any(names_partner) & ~siblings
        )
        filing_apart = _filing_apart(person, year, head_or_spouse, first, second)
        belongs |= filing_apart & unit.any(filing_apart & group_parent)
        leaves = ~child & ~belongs & (older_sibling | outside_relative)

        # Leaving out one relative while another stays with their income can
        # move the group further from BEM 205 than counting everyone. So
        # nobody leaves unless each adult who stays is a parent or stepparent
        # of a child in care, or a parent of that child's brother or sister.
        return leaves & ~unit.any(~(child | belongs | leaves))
