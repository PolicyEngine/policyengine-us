from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.la.ldoe.ccap.eligibility._work_hours import (
    has_unclear_hours,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    linked_child_count,
)


class LaCCAPHouseholdRole(Enum):
    HEAD_OR_SPOUSE = "Head of household or spouse"
    POSSIBLE_SPOUSE = "Adult who may be the head of household or spouse"
    OTHER_MEMBER = "Another member of the household"
    NON_MEMBER = "Lives in the home but is not in the household"


class la_ccap_household_role(Variable):
    value_type = Enum
    possible_values = LaCCAPHouseholdRole
    default_value = LaCCAPHouseholdRole.OTHER_MEMBER
    entity = Person
    definition_period = MONTH
    label = "Louisiana CCAP household role"
    documentation = (
        "If the inputs show the place of everyone aged 18 or older in the home, the "
        "child's parent and the spouse count in full, and an adult who is neither, "
        "such as a grandparent or a dependent aged 18 or older, does not count. "
        "Otherwise every adult who heads a tax return, or is the spouse on one, "
        "counts with wages and the net of self-employment and farm income, and "
        "household income is at least the full income of a parent whom ids name. That "
        "holds beside a partner or a relative without any entry, beside a dependent "
        "aged 18 or older unless ids name both of the child's parents, and for two "
        "adults on one tax return in different marital units. It also holds for two "
        "parents who each have a child in care, unless they are married or named "
        "together for one child, and for a home with another adult and no grown "
        "parent who is capable of self-care. It holds beside a person who would not "
        "count if the parent or the spouse has a business loss and works less than "
        "twice the required hours in all, until la_ccap_minimum_wage_weekly_hours is "
        "entered. "
        "A shared marital unit, is_household_spouse beside is_household_head, or "
        "cohabitating_spouses on the tax returns of exactly two adults shows a "
        "spouse. If ids name two other people as the child's parents and one of them "
        "lives in the home, an adult does not count, unless an input shows a possible "
        "partner: one of these entries, is_unmarried_partner_of_household_head, "
        "parent ids naming both adults, or their child counts. An adult whose "
        "own_children_in_household exceeds what ids and the parent's count can "
        "explain separately may be a partner, including a stepparent. This count "
        "alone does not identify a partner who shares a parent id with a head, is "
        "married to someone else or, if a parent can care for the child, is entered "
        "as the partner or spouse of a household head who is neither the child's "
        "parent nor that parent's spouse. It also identifies nobody beside a "
        "married couple whom every child in care names, unless another entry shows "
        "a partner, and, if a parent can care for the child, no parent of the "
        "head whom ids name. "
        "Unless exempt, a dependent aged 18 or older "
        "must meet the activity rule if the child in care names both the dependent "
        "and the sole head on the same return, or if own_children_in_household "
        "exceeds what parent IDs, other children and a grown child can explain. "
        "This excludes the head's own child, anyone entered as "
        "is_parent_of_filer_or_spouse and, if a parent can care for the child, a "
        "grandparent whom the parent's own ids name or who is entered as "
        "is_grandparent_of_filer_or_spouse. Beside two parents who are a couple, the "
        "count needs a partner entry too. From 12 to under "
        "15 years older than the youngest unlinked adult, it needs one as well. "
        "A shared "
        "marital unit or is_household_spouse beside is_household_head can identify "
        "a stepparent at least 15 years older than the parent. A possible partner "
        "counts as in a home that the inputs do not settle, because the rule "
        "names a non-legal spouse without defining the term. "
        "A child under 18 on the tax return of an "
        "adult who does not count is left out too, unless ids name the head of "
        "household or the spouse as its parent, or their own_children_in_household "
        "count accounts for every possible child. If that return also claims the child "
        "in care, ids have to show that the other child has other parents. Parent "
        "ids, is_parent_of_filer_or_spouse and the entries for a spouse show an "
        "adult's place. "
        "Three adults still count although the inputs could show more. The amounts are "
        "for February 2026, with one child of 2 in care that costs $15,600 a year. "
        "(1) A grandparent who claims the child, with only "
        "is_parent_of_filer_or_spouse entered: beside $90,000 in wages the family "
        "gets $0, and the rule gives $924. Parent ids for the parent and the child "
        "settle it. (2) A grandparent "
        "whose tax return claims the child's grown parent, with parent ids: beside "
        "$90,000 in wages the family gets $0, and the rule gives $924. A tax unit for "
        "the parent and the child settles it. (3) A grown child on the parent's tax "
        "return, with parent ids that name only one parent of the child in care: "
        "beside $60,000 in wages the family gets $0, and the rule gives $924. Naming "
        "both parents settles it."
    )
    reference = "https://www.doa.la.gov/media/043btqeh/28v165.docx"
    defined_for = StateCode.LA

    def formula(person, period, parameters):
        # LAC 28:CLXV.103: a household is the head of household, the legal or
        # non-legal spouse and the children under 18 who depend on them. The head
        # of household is the child's parent, or another adult who supports the
        # child if no grown parent lives in the home or the parent "is disabled
        # and is unable to care for himself and his child(ren)."
        year = period.this_year
        tax_unit = person.tax_unit
        spm_unit = person.spm_unit
        tax_unit_id = tax_unit.reference_entity.members_entity_id
        spm_unit_id = spm_unit.reference_entity.members_entity_id
        adult = person("is_tax_unit_head_or_spouse", year)
        grown = ~person("is_child", year)
        in_care = person("la_ccap_monthly_days", period) > 0
        eligible_child = person("la_ccap_eligible_child", period)
        child = where(spm_unit.any(in_care), in_care, eligible_child)

        # Rows of the parents whom each person's ids name in the SPM unit.
        parent_rows = [
            where((row >= 0) & (spm_unit_id[row] == spm_unit_id), row, -1)
            for row in co_resident_parent_indices(person, year)
        ]

        def has_parent_in(group):
            return np.any([(row >= 0) & group[row] for row in parent_rows], axis=0)

        def is_parent_of(group):
            named = np.zeros(person.count, dtype=bool)
            for row in parent_rows:
                named[row[group & (row >= 0)]] = True
            return named

        # The tax unit of the child's parent, or the child's own tax unit if no
        # id names a grown parent in the home, holds the head and the spouse.
        parent = adult & is_parent_of(child)
        unnamed = child & ~has_parent_in(grown)
        head_unit = tax_unit.any(parent | unnamed) | ~spm_unit.any(child)
        parent_of_filer = person("is_parent_of_filer_or_spouse", year)
        parent_of_filer = parent_of_filer & spm_unit.any(grown & ~parent_of_filer)
        head = adult & head_unit & ~parent_of_filer
        # A parent and a grown child on one tax return are not spouses.
        relative = np.zeros(person.count, dtype=bool)
        for row in parent_rows:
            pair = head & (row >= 0) & head[row] & (tax_unit_id[row] == tax_unit_id)
            relative |= pair
            relative[row[pair]] = True
        head = parent | (head & ~relative)
        # If every parent in the home is under 18 or entered as incapable of
        # self-care, another adult can be the head of household. A child without
        # ids has the head and the spouse of its tax unit as parents.
        parents = (grown & is_parent_of(child)) | (head & tax_unit.any(unnamed))
        incapable = person("is_incapable_of_self_care", year)
        able_parent = parents & grown & ~incapable
        no_able_parent = spm_unit.any(parents) & ~spm_unit.any(able_parent)
        # A spouse can file apart from the head. A shared marital unit shows the
        # couple, and so do is_household_spouse beside is_household_head, and
        # cohabitating_spouses on the tax returns of exactly two adults.
        household_head = person("is_household_head", year)
        household_spouse = person("is_household_spouse", year)
        entered = adult & (household_head | household_spouse)
        entered_couple = (
            entered
            & (spm_unit.sum(entered) == 2)
            & (spm_unit.sum(entered & household_head) == 1)
            & (spm_unit.sum(entered & household_spouse) == 1)
        )
        reports_spouse = (
            adult
            & (person.marital_unit.nb_persons() == 1)
            & tax_unit("cohabitating_spouses", year)
        )
        reported_couple = (
            reports_spouse
            & (spm_unit.sum(reports_spouse) == 2)
            & (tax_unit.sum(reports_spouse) == 1)
        )
        spouse = (person.marital_unit.nb_persons() == 2) & person.marital_unit.any(head)
        for couple in (entered_couple, reported_couple):
            spouse = spouse | (couple & spm_unit.any(couple & head))
        head = head | (
            adult
            & spouse
            & ~(parent_of_filer | is_parent_of(head) | has_parent_in(head))
        )

        def is_one_family(group):
            # One adult, or two who are married or whom ids name together as
            # the parents of a child in care.
            pair = person.marital_unit.sum(group) == 2
            for couple in (entered_couple, reported_couple):
                pair = pair | (couple & (spm_unit.sum(couple & group) == 2))
            both_home = child & (parent_rows[0] >= 0) & (parent_rows[1] >= 0)
            for row in parent_rows:
                pair[row[both_home]] = True
            count = spm_unit.sum(group)
            return (count == 1) | ((count == 2) & ~spm_unit.any(group & ~pair))

        # A child whose ids name nobody in this SPM unit can explain either
        # adult's count, even if both parents are named but live elsewhere.
        # Allow for a grown child at least 15 years younger on either side.
        unlinked = (parent_rows[0] < 0) & (parent_rows[1] < 0)
        age = person("age", year)
        youngest_grown = spm_unit.min(where(grown & unlinked, age, np.inf))
        could_be_parent = age - youngest_grown >= PARENT_AGE_GAP
        may_have_grown_child = age - youngest_grown >= 15
        own = person("own_children_in_household", year)
        remaining = own - linked_child_count(person, year)
        head_remaining = spm_unit.max(where(head & ~may_have_grown_child, remaining, 0))
        available = max_(spm_unit.sum(~grown & unlinked) - head_remaining, 0)
        # An unexplained count alone does not make a sibling or someone
        # else's spouse a partner. The entered partner or spouse of another
        # household head is that person's spouse if a parent can care for the child.
        # Otherwise that household head may be the head here. Siblings can name
        # an absent parent in either slot. Compare only co-residents in the same
        # SPM unit.
        partner = person("is_unmarried_partner_of_household_head", year)
        linked = household_spouse | partner
        parent_1 = person("parent_1_id", year)
        parent_2 = person("parent_2_id", year)
        marital_unit_id = person.marital_unit.reference_entity.members_entity_id
        married = person.marital_unit.nb_persons() == 2
        other_spouse = np.zeros(person.count, dtype=bool)
        sibling = np.zeros(person.count, dtype=bool)
        rows = np.arange(person.count)
        for row in household_member_indices(person):
            other = (row >= 0) & (spm_unit_id[row] == spm_unit_id) & (row != rows)
            other_spouse |= (
                other & married & (marital_unit_id[row] == marital_unit_id) & ~head[row]
            )
            other_spouse |= (
                other & linked & household_head[row] & ~head[row] & ~no_able_parent
            )
            for parent_id in (parent_1, parent_2):
                shared = (parent_id == parent_1[row]) | (parent_id == parent_2[row])
                sibling |= other & head[row] & (parent_id != 0) & shared
        shares_child = (remaining > available) & ~(
            may_have_grown_child | other_spouse | sibling
        )

        # A possible partner can be shown by a household relationship, a
        # cohabiting spouse on a return, or a shared child shown by ids or
        # counts, including a stepchild.
        may_be_household_head = household_head | ~person.household.any(household_head)
        both_parents_home = (parent_rows[0] >= 0) & (parent_rows[1] >= 0)
        shown_partner = (
            (linked & spm_unit.any(head & may_be_household_head))
            | (may_be_household_head & spm_unit.any(head & linked))
            | (
                ~spm_unit.any(reported_couple)
                & (reports_spouse | spm_unit.any(head & reports_spouse))
            )
            | is_parent_of(both_parents_home & has_parent_in(head))
        )
        # The head and the spouse are known if they're married and every child
        # in care names both. Then a count alone shows no other partner.
        both_heads = both_parents_home & head[parent_rows[0]] & head[parent_rows[1]]
        settled_couple = (
            (spm_unit.sum(head) == 2)
            & (spm_unit.sum(head & spouse) == 2)
            & spm_unit.any(child)
            & ~spm_unit.any(child & ~both_heads)
        )
        shares_child = shares_child & (~settled_couple | shown_partner)
        # Nor is a parent of the head, as long as the head can care for the child.
        may_be_partner = (shares_child | shown_partner) & ~(
            head | has_parent_in(head) | (is_parent_of(head) & ~no_able_parent)
        )
        # Another adult is not the spouse if the inputs show a parent of the
        # filer, of the head or of the spouse, or that both parents of every
        # child in care are other people. That holds only if a parent can care
        # for the child. §103 does not define the "non-legal spouse", so a
        # partner counts as one unless ids name two other people as the parents,
        # one of them lives in the home and nothing else shows a partner. If
        # neither parent lives in the home, another adult may be the partner of
        # the head of household, unless ids make that adult the head's own child.
        both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
        all_named = ~spm_unit.any(child & ~both_named)
        every_child_named = ~spm_unit.any(child & ~has_parent_in(parent))
        not_spouse = ~no_able_parent & (
            parent_of_filer
            | is_parent_of(head)
            | (all_named & (every_child_named | has_parent_in(head)) & ~may_be_partner)
        )
        non_member = (
            adult
            & ~head
            & not_spouse
            & spm_unit.any(head)
            & (~head_unit | tax_unit.any(head))
        )
        # The people whom only such adults claim depend on them, not on the head,
        # unless ids name the head as their parent, or name them as a parent of
        # the child in care. If the same tax return claims the child in care, the
        # others may be the head's children too, so ids have to show otherwise.
        other_parents = both_named | has_parent_in(non_member)
        # §103 counts dependent children under 18 regardless of who claims
        # them. Only infer a link when the parent's count leaves no choice.
        # Children with two named parents and grown children can only use
        # up places in the count where an id already links them to this adult.
        fixed = linked_child_count(person, year, grown | both_named)
        possible = person.household.sum(~grown & ~both_named)
        accounts_for_all = spm_unit.any(
            head & grown & (own > 0) & (own == fixed + possible)
        )
        inferred_child = ~grown & ~other_parents & accounts_for_all
        others_dependent = (
            tax_unit.any(non_member)
            & ~tax_unit.any(adult & ~non_member)
            & ~inferred_child
            & ~(adult | child | is_parent_of(child) | has_parent_in(head))
            & (other_parents | ~tax_unit.any(child))
        )
        # If the inputs do not show the place of each grown person in the home,
        # every adult counts as one who may be the head of household or the
        # spouse. The one exception is a parent whom ids name for every child in
        # care, who is in the household whatever the others are. A dependent
        # aged 18 or older may be the child's parent, unless ids name two others.
        # Then the dependent is outside, because §103 counts children under 18.
        # A parent of the filer, the head or the spouse is neither a spouse
        # nor a child under 18, even when claimed as a dependent.
        other_dependent = (
            ~adult
            & ~is_parent_of(child)
            & ~no_able_parent
            & (parent_of_filer | is_parent_of(head) | (all_named & ~may_be_partner))
        )
        placed = head | non_member | other_dependent
        known = is_one_family(head) & ~spm_unit.any((grown | adult) & ~placed)
        outside = non_member | others_dependent | (grown & ~head)
        # Beside a person outside the household, a business loss in one entry of
        # weekly hours can hide that the head or the spouse has too few paid
        # hours. Everyone counts then until the qualifying hours are entered.
        activity = parameters(period).gov.states.la.ldoe.ccap.activity
        special_needs = person("la_ccap_special_needs_child", period) & ~outside
        required_hours = where(
            spm_unit.any(special_needs),
            activity.special_needs_weekly_hours,
            activity.weekly_hours,
        )
        unclear_hours = has_unclear_hours(person, period, parameters, required_hours)
        known = known & ~(spm_unit.any(outside) & spm_unit.any(head & unclear_hours))
        named_parent = (
            parent & is_one_family(parent) & every_child_named & ~no_able_parent
        )
        # A count alone cannot distinguish a partner from the filer's parent,
        # whom an entry or a parent's own parent ids can show. §103 makes a parent
        # who can care for the child the head, even as someone else's dependent.
        # A child in care can name both parents even when no count is left. Beside
        # two heads who are a couple, a count alone shows no further spouse.
        second_parent = (
            is_parent_of(child & both_parents_home & has_parent_in(head))
            & tax_unit.any(head)
            & (spm_unit.sum(head) == 1)
        )
        grandparent = person("is_grandparent_of_filer_or_spouse", year)
        grandparent = grandparent | is_parent_of(head | able_parent)
        couple_heads = is_one_family(head) & (spm_unit.sum(head) == 2)
        count_suffices = ~could_be_parent & ~couple_heads
        dependent_partner = (
            grown
            & ~(parent_of_filer | (grandparent & ~no_able_parent))
            & may_be_partner
            & (second_parent | (shares_child & (count_suffices | shown_partner)))
        )
        return select(
            [
                known & outside,
                where(known, head, named_parent),
                adult | dependent_partner,
            ],
            [
                LaCCAPHouseholdRole.NON_MEMBER,
                LaCCAPHouseholdRole.HEAD_OR_SPOUSE,
                LaCCAPHouseholdRole.POSSIBLE_SPOUSE,
            ],
            default=LaCCAPHouseholdRole.OTHER_MEMBER,
        )
