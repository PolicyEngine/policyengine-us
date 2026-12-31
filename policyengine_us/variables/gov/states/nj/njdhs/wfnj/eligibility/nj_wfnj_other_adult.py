from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
    possible_parent,
)


class nj_wfnj_other_adult(Variable):
    value_type = bool
    entity = Person
    label = "Relative or unmarried partner outside the New Jersey WFNJ family"
    definition_period = MONTH
    defined_for = StateCode.NJ
    # N.J.A.C. 10:90-2.7(a)1 and 2.10, PDF pages 48 and 59-60.
    reference = "https://nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_90%20WORK%20FIRST%20NEW%20JERSEY%20PROGRAM.PDF#page=48"
    documentation = """
    Each child names a parent here. Shared parent ids show a sibling of a
    parent, and a parent's own id for their parent shows a grandparent.
    The unmarried partner entry needs both parent ids for every child.

    Each child must be a citizen. A parent must be a citizen or a qualified
    lawful permanent resident who has completed the wait under 2.10.
    Keep the previous grant if a parent receives SSI or any other adult
    is unidentified or could be a parent, spouse, grown child or caregiver.
    Support received by another adult could be for a child here and also
    leaves the grant unchanged.
    With multiple other adults, keep the previous grant if a parent has
    wages without hours and an outside adult has profit and pays support.
    Changing only some months can increase the error for the year.
    Even an identified adult leaves only in months when the remaining
    family's entries settle the grant (nj_wfnj_family_settled).
    """

    def formula_2015_01_01(person, period, parameters):
        year = period.this_year
        home = person.spm_unit
        unit = home.reference_entity.members_entity_id
        child = person("nj_wfnj_dependent_child", period)
        links = co_resident_parent_indices(person, year)
        parent = person.filled_array(False)
        has_parent = person.filled_array(False)
        for index in links:
            here = (index >= 0) & (unit[index] == unit) & ~child[index]
            has_parent |= here
            parent[index[child & here]] = True

        other = ~child & ~parent
        status = person("immigration_status", year).decode_to_str()
        citizen = status == "CITIZEN"
        # Immigration eligibility itself depends on family settlement.
        wait = parameters(period).gov.hhs.tanf.five_year_bar_years
        resident = (
            (status == "LEGAL_PERMANENT_RESIDENT")
            & person("is_citizen_or_legal_immigrant", year)
            & (person("nj_wfnj_years_since_us_entry", period) >= wait)
        )
        on_ssi = person("receives_ssi", period) | (person("ssi", period) > 0)
        family = (
            home.any(child)
            & ~home.any(child & ~has_parent)
            & ~home.any(child & ~citizen)
            & ~home.any(parent & ~(citizen | resident))
            & ~home.any(parent & on_ssi)
        )

        first = person("parent_1_id", year)
        second = person("parent_2_id", year)
        sibling = person.filled_array(False)
        for member in group_member_indices(home):
            named_parent = (member >= 0) & parent[member]
            for own in (first, second):
                shared = (own == first[member]) | (own == second[member])
                sibling |= named_parent & (own != 0) & shared

        grandparent = person.filled_array(False)
        grown_child = person.filled_array(False)
        for index in links:
            here = (index >= 0) & (unit[index] == unit)
            grandparent[index[parent & here]] = True
            grown_child |= here & parent[index]

        marked = person("is_unmarried_partner_of_household_head", year)
        two_adults = person.household.sum(~child) == 2
        complete = ~home.any(child & ((first == 0) | (second == 0)))
        partner = complete & (marked | (two_adults & home.any(parent & marked)))

        marital = person.marital_unit
        spouse = marital.any(parent) & ~marital("is_couple_inferred_from_ages", year)
        unclear = (
            (linked_child_count(person, year, child) > 0)
            | possible_parent(person, year)
            | grown_child
            | person("is_grandparent_raising_grandchild", year)
            | (person("child_support_received", year) > 0)
            | spouse
        )
        identified = (sibling | grandparent | partner) & ~unclear

        # Without a parent's hours, February through July can still count
        # outside profit without deducting support. A smaller January grant
        # and larger late-year grants can then increase the annual error.
        missing_hours = (person("employment_income_before_lsr", year) > 0) & (
            person("weekly_hours_worked_before_lsr", year) <= 0
        )
        pays_from_profit = (person("self_employment_income_before_lsr", year) > 0) & (
            person("child_support_expense", year) > 0
        )
        mixed_year = (
            (home.sum(other) > 1)
            & home.any(parent & missing_hours)
            & home.any(other & pays_from_profit)
        )
        return other & family & ~home.any(other & ~identified) & ~mixed_year
