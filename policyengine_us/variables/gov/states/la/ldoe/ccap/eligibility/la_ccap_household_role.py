from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class LaCCAPHouseholdRole(Enum):
    HEAD_OR_SPOUSE = "Head of household or spouse"
    POSSIBLE_SPOUSE = "Adult who may be the spouse"
    OTHER_MEMBER = "Another member of the household"
    NON_MEMBER = "Lives in the home but is not in the household"


class la_ccap_household_role(Variable):
    value_type = Enum
    possible_values = LaCCAPHouseholdRole
    default_value = LaCCAPHouseholdRole.OTHER_MEMBER
    entity = Person
    definition_period = MONTH
    label = "Louisiana CCAP household role"
    reference = "https://www.doa.la.gov/media/043btqeh/28v165.docx"
    defined_for = StateCode.LA

    def formula(person, period, parameters):
        # LAC 28:CLXV.103: a household is the head of household, the legal or
        # non-legal spouse and the children who depend on them. The head of
        # household is the child's parent, or another adult who supports the
        # child if no grown parent lives in the home.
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
        # A spouse can file apart from the head.
        head = head | (
            adult
            & (person.marital_unit.nb_persons() == 2)
            & person.marital_unit.any(head)
            & ~(parent_of_filer | is_parent_of(head) | has_parent_in(head))
        )

        # Another adult is not the spouse if the inputs show a parent of the
        # filer, of the head or of the spouse, a grandparent who raises a
        # child other than those in care, or that both parents of every child
        # in care are other people.
        raises_other_child = person(
            "is_grandparent_raising_grandchild", year
        ) & ~tax_unit.any(child)
        parent_1 = person("parent_1_id", year)
        parent_2 = person("parent_2_id", year)
        both_named = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
        not_spouse = (
            parent_of_filer
            | is_parent_of(head)
            | raises_other_child
            | ~spm_unit.any(child & ~both_named)
        )
        non_member = (
            adult
            & ~head
            & not_spouse
            & spm_unit.any(head)
            & (~head_unit | tax_unit.any(head))
        )
        # The people whom only such adults claim depend on them, not on the head.
        others_dependent = (
            tax_unit.any(non_member)
            & ~tax_unit.any(child | (adult & ~non_member))
            & ~has_parent_in(head)
        )
        return select(
            [non_member | others_dependent, head, adult],
            [
                LaCCAPHouseholdRole.NON_MEMBER,
                LaCCAPHouseholdRole.HEAD_OR_SPOUSE,
                LaCCAPHouseholdRole.POSSIBLE_SPOUSE,
            ],
            default=LaCCAPHouseholdRole.OTHER_MEMBER,
        )
