from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    can_be_parent,
    is_child_in_own_unit,
    people_in_unit,
    shares_parent,
    with_linked_families,
    young_family_is_split,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
)


class fl_tca_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Florida TCA eligible"
    documentation = """
    A high school student of 18 counts as the caretaker of a younger child in the
    SPM unit who can be a relative. Without an entry the model takes the two for
    relatives, so enter is_related_to_head_or_spouse as false for somebody unrelated.
    A parent_1_id or parent_2_id that the child shares with a partner under 18
    (is_unmarried_partner_of_household_head) shows the partner's brother or sister.
    If the student is the only adult in the SPM unit, such a child doesn't count
    unless the child shares one with the student too, so enter both parents of a
    half brother or sister. The id can name a parent who lives elsewhere.
    """
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.0252.html",
        "https://www.myflfamilies.com/services/public-assistance/temporary-cash-assistance",
    )
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        # A minor child who lives with somebody (section 414.095(2)(a)4), or a
        # pregnancy far enough along (section 414.095(5)). Somebody must also be
        # left to pay for: the only child may receive SSI, but not everybody.
        # A child without an adult in the SPM unit lives with somebody if an adult
        # has another one in the household. So does a young parent whose child can have
        # another SPM unit. If everybody there receives SSI, nobody can get a grant.
        # Parent ids can link a family between SPM units (see family_units).
        spm_unit = with_linked_families(spm_unit, period, parameters)
        members = spm_unit.members
        in_unit = members("fl_tca_is_in_filing_unit", period)
        minor_child = members("fl_tca_minor_child", period)
        # Two minor children alone need a named or possible parent among them.
        unit = spm_unit.members_entity_id
        named = np.zeros(members.count, dtype=bool)
        for parent in co_resident_parent_indices(members, period):
            named |= minor_child & (parent >= 0) & (unit[parent] == unit)
        # Somebody within the age limits can still be the one with whom another
        # child lives: a parent whom a child count shows, or an adult caretaker
        # relative of 18 or more (section 414.0252(11)) beside a younger child. An
        # entry of false for is_related_to_head_or_spouse shows somebody unrelated.
        shown_parent = (members("own_children_in_household", period.this_year) > 0) & (
            members.spm_unit.sum(minor_child) > minor_child
        )
        adult_age = parameters(
            period
        ).gov.hhs.tanf.cash.eligibility.age_limit.non_student
        of_age = each_age_in_month(members, period) >= adult_age
        younger = minor_child & ~of_age
        # An unmarried partner can head a separate tax unit without being
        # related to the household head by blood or marriage.
        year = period.this_year
        partner = members("is_unmarried_partner_of_household_head", year)
        related = members("is_related_to_head_or_spouse", year) & ~partner
        # A shared parent id shows a brother or sister of somebody of 18 or more, or of
        # the partner. A second person of 18 could be one of the partner's relatives.
        sibling = np.zeros(members.count, dtype=bool)
        of_partner = np.zeros(members.count, dtype=bool)
        for row in group_member_indices(members.spm_unit):
            shared = (row >= 0) & shares_parent(members, year, row)
            sibling |= shared & of_age[row]
            of_partner |= shared & partner[row]
        one_of_age = members.spm_unit.sum(of_age) == 1
        of_partner &= ~sibling & one_of_age
        # Section 414.0252(8): a minor child isn't married.
        unmarried = members.marital_unit.nb_persons() != 2
        child = younger & unmarried & ~partner & ~of_partner
        # Ids that show only brothers and sisters outweigh an entry of unrelated.
        # With anybody else here, the group would be larger than the family.
        adult_relative = (
            of_age
            & members.spm_unit.any(child)
            & (
                (related & members.spm_unit.any(younger & related))
                | ~members.spm_unit.any(~sibling)
            )
        )
        # Another home's entry of age_in_month gives everybody here a zero. Then age
        # counts only for one person of 18 or more who lives with younger relatives
        # alone, because the group has everybody in the SPM unit.
        others = ~of_age & ~(child & (related | sibling))
        only_family = one_of_age & ~members.spm_unit.any(others)
        adult_relative &= only_family | (members("age_in_month", period) >= adult_age)
        caretaker = (
            ~minor_child
            | named
            | can_be_parent(members, period, minor_child)
            | shown_parent
            | adult_relative
        )
        shares_unit = (people_in_unit(spm_unit, period) > 1) & spm_unit.any(caretaker)
        split = young_family_is_split(members, period, parameters)
        residence = young_family_is_split(members, period, parameters, residence=True)
        shares_home = shares_unit | spm_unit.any(residence)
        # Section 414.0252(8): a minor child isn't married. The model never pairs
        # anybody under 18 because of their age, so an entry shows such a marriage.
        married = (members.marital_unit.nb_persons() == 2) & ~split
        has_child = (shares_home & spm_unit.any(minor_child & ~married)) | spm_unit.any(
            is_child_in_own_unit(members, period, parameters)
        )
        pregnant = spm_unit.any(members("fl_tca_pregnancy_eligible", period) & in_unit)
        demographic_eligible = (has_child & spm_unit.any(in_unit)) | pregnant

        # Use federal immigration eligibility (at least one citizen or qualified
        # immigrant among the people who are left)
        immigration_eligible = spm_unit.any(
            members("is_citizen_or_legal_immigrant", period.this_year) & in_unit
        )

        # Must pass both income tests
        gross_income_eligible = spm_unit("fl_tca_gross_income_eligible", period)
        net_income_eligible = spm_unit("fl_tca_net_income_eligible", period)

        # Must pass resource test
        resource_eligible = spm_unit("fl_tca_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & gross_income_eligible
            & net_income_eligible
            & resource_eligible
        )
