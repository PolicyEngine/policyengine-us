from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.eligibility.mi_ccap_child_income_waived import (
    _filing_apart,
)
from policyengine_us.variables.gov.states.mi.mdhhs.ccap.mi_ccap_authorized_hours import (
    _filers_without_ties,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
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
        if not p.program_group_is_limited:
            return np.zeros(person.count, dtype=bool)

        year = period.this_year
        age = each_age_in_month(person, period)
        in_care = person("mi_ccap_child_in_care", period)
        first, second = co_resident_parent_indices(person, year)
        own = person("own_children_in_household", year)
        linked = linked_child_count(person, year)
        unit = person.spm_unit

        # Parent IDs apply all year. A named parent turning 18 does not
        # become a sibling of the child in care before their birthday.
        unit_id = unit.reference_entity.members_entity_id
        group_parent = np.zeros(person.count, dtype=bool)
        for index in (first, second):
            valid = (index >= 0) & (unit_id[index] == unit_id)
            group_parent[index[in_care & valid]] = True
        year_end_age = person("age", year)
        young_parent = group_parent & ((age < 18) | (year_end_age == 18))
        couple = person.marital_unit
        inferred = couple("is_couple_inferred_from_ages", year)
        head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        filing_apart = _filing_apart(person, year, head_or_spouse, first, second)
        family_parent = (
            group_parent
            | (couple.any(group_parent) & ~inferred)
            | (filing_apart & unit.any(filing_apart & group_parent))
        )
        # BEM 205 pp. 1-2. A teen naming the child's grandparent can be
        # an aunt or uncle even when the child's other parent is unknown.
        care_grandparent = np.zeros(person.count, dtype=bool)
        for index in (first, second):
            valid = (index >= 0) & (unit_id[index] == unit_id)
            care_grandparent[index[group_parent & valid]] = True
        names_home = np.zeros(person.count, dtype=bool)
        names_family = np.zeros(person.count, dtype=bool)
        names_grandparent = np.zeros(person.count, dtype=bool)
        for index in (first, second):
            valid = (index >= 0) & (unit_id[index] == unit_id)
            names_home |= valid
            names_family |= valid & family_parent[index]
            names_grandparent |= valid & care_grandparent[index]
        id_1 = person("parent_1_id", year)
        id_2 = person("parent_2_id", year)
        care_complete = ~unit.any(
            in_care & ~((id_1 != 0) & (id_2 != 0) & (id_1 != id_2))
        )
        not_sibling = (
            ~in_care
            & ~group_parent
            & (age < 18)
            & (year_end_age >= 18)
            & names_home
            & ~names_family
            & (care_complete | names_grandparent)
        )
        child = in_care | (
            (age < 18) & ~(group_parent & (year_end_age >= 18)) & ~not_sibling
        )
        needs_parent = child & (in_care | (year_end_age < 18))

        # An 18-year-old sibling ages out. Keep a possible young parent
        # when every child in care is at least 15 years younger and none
        # names a parent in the home.
        older_sibling = (
            (((age >= 18) & (age < 19)) | not_sibling)
            & person("is_tax_unit_dependent", year)
            & (own == 0)
            & (linked == 0)
            & unit.any(in_care & ((age > 18 - 15) | (first >= 0) | (second >= 0)))
        )
        has_parent = np.zeros(person.count, dtype=bool)
        parent = np.zeros(person.count, dtype=bool)
        links = []
        for index in (first, second):
            valid = (
                (index >= 0)
                & (unit_id[index] == unit_id)
                & ((age[index] >= 18) | group_parent[index])
            )
            links.append((index, child & valid))
            has_parent |= valid & (year_end_age[index] >= 18)
            parent[index[child & valid]] = True
        # The other parent of a brother or sister under 18 belongs too.
        sibling = np.any(
            [valid & group_parent[index] for index, valid in links], axis=0
        )
        for index, valid in links:
            group_parent[index[sibling & valid]] = True

        # A parent or grown child of a group parent can still be needed
        # as a parent in their own right.
        # Trace relatives through an identified spouse as well.
        trace_parent = parent | (couple.any(parent) & ~inferred)
        relative = np.zeros(person.count, dtype=bool)
        for index in (first, second):
            same_unit = (index >= 0) & (unit_id[index] == unit_id)
            relative |= same_unit & trace_parent[index]
            relative[index[trace_parent & same_unit]] = True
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
        relative |= couple.any(relative & ~parent) & ~inferred
        outside_relative = (
            ~unit.any(needs_parent & ~has_parent) & ~parent & relative & (own <= linked)
        )

        # Without parent links, the head and spouse of the child's tax unit
        # stand for the parents. A group parent's spouse belongs too. Without
        # marital units, ages alone can pair someone with their own parent.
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
        siblings = (
            inferred
            & ~person.tax_unit("cohabitating_spouses", year)
            & couple.any(
                (row != first_member)
                & (unit_id == unit_id[first_member])
                & shared_parent
            )
        )
        belongs = group_parent | (
            couple.any(group_parent)
            & ~couple.any(names_partner)
            & ~(siblings & outside_relative)
        )
        belongs |= filing_apart & unit.any(filing_apart & group_parent)

        # BEM 205 pp. 1-2. A guardian can file for a child without being
        # the child's parent. A possible sibling aging out needs no link.
        adult = age >= 18
        grandparent = (
            head_or_spouse
            & person("is_grandparent_raising_grandchild", year)
            & (unit.sum(adult) == couple.sum(adult))
        )
        both_named = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        settled = (
            (first < 0) & (second < 0) & (both_named | person.tax_unit.any(grandparent))
        )
        guardian_group = unit.any(child) & ~unit.any(
            (needs_parent & ~settled) | (adult & (own > linked))
        )
        leaves = ~child & ~belongs & (older_sibling | outside_relative)
        # A young parent's unrelated co-filer contributes neither income
        # nor hours when the children in care have complete parent IDs.
        if p.child_specific_payments and np.any(young_parent):
            unrelated = _filers_without_ties(person, period, in_care, head_or_spouse)
            leaves |= unit.any(young_parent) & unrelated & ~child & ~belongs

        # Leaving out one relative while another stays with their income can
        # move the group further from BEM 205 than counting everyone. So
        # nobody leaves unless each adult who stays is a parent or stepparent
        # of a child in care, or a parent of that child's brother or sister.
        return (guardian_group & ~child) | (
            leaves & ~unit.any(~(child | belongs | leaves))
        )
