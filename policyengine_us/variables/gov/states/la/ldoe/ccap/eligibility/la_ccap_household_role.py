from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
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
        "parent who is capable of self-care. A child under 18 on the tax return of an "
        "adult who does not count is left out too, unless ids name the head of "
        "household or the spouse as its parent. If that return also claims the child "
        "in care, ids have to show that the other child has other parents. Parent "
        "ids, is_parent_of_filer_or_spouse and marital units show an adult's place. "
        "Four adults still count although the inputs could show more. The amounts are "
        "for February 2026, with one child of 2 in care that costs $15,600 a year. "
        "(1) A grandparent who claims the child, with only "
        "is_parent_of_filer_or_spouse entered: beside $90,000 in wages the family "
        "gets $0, and the rule gives $924. Parent ids for the parent and the child "
        "settle it. (2) A grandparent who is a dependent on the parent's tax return: "
        "with $26,000 of Social Security, a parent with $45,000 gets $0, and the rule "
        "gives $880. Without income, a parent with $60,000 gets $858, and the rule "
        "gives $0. A tax unit of the grandparent's own settles it. (3) A grandparent "
        "whose tax return claims the child's grown parent, with parent ids: beside "
        "$90,000 in wages the family gets $0, and the rule gives $924. A tax unit for "
        "the parent and the child settles it. (4) A grown child on the parent's tax "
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
        # A spouse can file apart from the head.
        head = head | (
            adult
            & (person.marital_unit.nb_persons() == 2)
            & person.marital_unit.any(head)
            & ~(parent_of_filer | is_parent_of(head) | has_parent_in(head))
        )

        def is_one_family(group):
            # One adult, or two who are married or whom ids name together as
            # the parents of a child in care.
            pair = person.marital_unit.sum(group) == 2
            both_home = child & (parent_rows[0] >= 0) & (parent_rows[1] >= 0)
            for row in parent_rows:
                pair[row[both_home]] = True
            count = spm_unit.sum(group)
            return (count == 1) | ((count == 2) & ~spm_unit.any(group & ~pair))

        # Another adult is not the spouse if the inputs show a parent of the
        # filer, of the head or of the spouse, or that both parents of every
        # child in care are other people. That holds only if a parent can care
        # for the child. §103 does not define the "non-legal spouse", so a
        # partner counts as one unless ids name two other people as the parents
        # and one of them lives in the home. If neither does, another adult may be
        # the partner of the head of household, unless ids make that adult the
        # head's own child.
        parent_1 = person("parent_1_id", year)
        parent_2 = person("parent_2_id", year)
        both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
        all_named = ~spm_unit.any(child & ~both_named)
        every_child_named = ~spm_unit.any(child & ~has_parent_in(parent))
        not_spouse = ~no_able_parent & (
            parent_of_filer
            | is_parent_of(head)
            | (all_named & (every_child_named | has_parent_in(head)))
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
        others_dependent = (
            tax_unit.any(non_member)
            & ~tax_unit.any(adult & ~non_member)
            & ~(adult | child | is_parent_of(child) | has_parent_in(head))
            & (other_parents | ~tax_unit.any(child))
        )
        # If the inputs do not show the place of each grown person in the home,
        # every adult counts as one who may be the head of household or the
        # spouse. The one exception is a parent whom ids name for every child in
        # care, who is in the household whatever the others are. A dependent
        # aged 18 or older may be the child's parent, unless ids name two others.
        # Then the dependent is outside, because §103 counts children under 18.
        other_dependent = ~adult & all_named & ~is_parent_of(child) & ~no_able_parent
        placed = head | non_member | other_dependent
        known = is_one_family(head) & ~spm_unit.any((grown | adult) & ~placed)
        outside = known & (non_member | others_dependent | (grown & ~head))
        named_parent = (
            parent & is_one_family(parent) & every_child_named & ~no_able_parent
        )
        return select(
            [
                outside,
                where(known, head, named_parent),
                adult,
            ],
            [
                LaCCAPHouseholdRole.NON_MEMBER,
                LaCCAPHouseholdRole.HEAD_OR_SPOUSE,
                LaCCAPHouseholdRole.POSSIBLE_SPOUSE,
            ],
            default=LaCCAPHouseholdRole.OTHER_MEMBER,
        )
