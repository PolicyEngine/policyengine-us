from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.fl.dcf.tanf._family import (
    can_care_for_child,
    is_child_in_own_unit,
    lives_with_no_relative,
    people_in_unit,
    with_linked_families,
    young_family_is_split,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class fl_tca_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Florida TCA eligible"
    documentation = """
    A child with is_related_to_head_or_spouse set to false does not qualify
    if nobody else at home could be a parent or relative caretaker. For Florida
    cash assistance, leave this value true for a first cousin, niece, nephew
    or stepsibling. If the federal credits need false, as for a first cousin,
    enter fl_tca_is_in_filing_unit for everybody, with true for the child.
    A high school student of 18 counts as a relative caretaker of a younger child
    unless an entry says otherwise: false for one of the two, or an unmarried
    partner of the household head (is_unmarried_partner_of_household_head) who is
    one of them or is the only filer on the return of one. The same parent_1_id or
    parent_2_id for both shows a relative in any case. It can name a parent who
    lives elsewhere.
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
        unrelated = lives_with_no_relative(members, period, minor_child)
        # Two minor children alone need a named or possible parent among them, or an
        # adult relative.
        unit = spm_unit.members_entity_id
        named = np.zeros(members.count, dtype=bool)
        for parent in co_resident_parent_indices(members, period):
            named |= minor_child & (parent >= 0) & (unit[parent] == unit)
        can_care = can_care_for_child(
            members, period, parameters, minor_child, unrelated
        )
        caretaker = ~minor_child | named | can_care
        shares_unit = (people_in_unit(spm_unit, period) > 1) & spm_unit.any(caretaker)
        split = young_family_is_split(members, period, parameters)
        residence = young_family_is_split(members, period, parameters, residence=True)
        shares_home = shares_unit | spm_unit.any(residence)
        # Section 414.0252(8): a minor child isn't married. The model never pairs
        # anybody under 18 because of their age, so an entry shows such a marriage.
        married = (members.marital_unit.nb_persons() == 2) & ~split
        has_child = (
            shares_home & spm_unit.any(minor_child & ~married & ~unrelated)
        ) | spm_unit.any(is_child_in_own_unit(members, period, parameters) & ~unrelated)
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
