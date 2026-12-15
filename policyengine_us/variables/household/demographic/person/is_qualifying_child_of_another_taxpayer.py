from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
)


class is_qualifying_child_of_another_taxpayer(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Is another taxpayer's qualifying child"
    documentation = (
        "Whether the person is a qualifying child of a taxpayer in another "
        "tax unit, which IRC 32(c)(1)(B) bars from the EITC even with a "
        "qualifying child of their own. The EITC's qualifying-child test "
        "skips the support test (IRC 32(c)(3)(A)), so a person who pays for "
        "their own support can still be one. The model finds the other "
        "taxpayer in two ways. One is a dependency claim by a taxpayer the "
        "person lives with for more than half the year. The other is a "
        "parent (parent_1_id or parent_2_id) in the same household who heads "
        "another tax unit, or is the spouse there, when that unit must file "
        "or files to claim a refundable credit. The model counts sharing a "
        "household as living together for more than half the year, unless "
        "that parent claims the person (medicaid_claiming_tax_unit_id) and "
        "lives_with_claiming_taxpayer is false. The second way doesn't cover "
        "a person IRC 32(d)(2) treats as married, who is a qualifying child "
        "only of a taxpayer who can claim them (IRC 32(c)(3)(B)). Either way "
        "the person must meet the IRC 152(c)(3) age test and not file a "
        "joint return, and a person whose potential claimant meets the "
        "filing exception isn't that claimant's qualifying child. Other "
        "relatives who aren't claiming the person, such as siblings and "
        "grandparents, aren't recorded."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-B",
        "https://uscode.house.gov/us/usc/t26/s32/#c-3",
        "https://uscode.house.gov/us/usc/t26/s152/#c",
        "https://www.irs.gov/pub/irs-prior/p596--2025.pdf#page=16",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.irs.dependent.ineligible_age
        student = person("is_full_time_student", period)
        # IRC 152(c)(3)(B) treats the age test as met for a permanently and
        # totally disabled person of any age.
        meets_age_test = (
            person("age", period) < where(student, p.student, p.non_student)
        ) | person("is_permanently_and_totally_disabled", period)
        # IRC 152(c)(1)(E): a person who files a joint return isn't a
        # qualifying child. The exception for a joint return filed only to
        # claim a refund doesn't cover a return that claims the EITC.
        joint = person.tax_unit("tax_unit_is_joint", period)
        claimed_route = person(
            "is_dependent_elsewhere_without_filing_exception", period
        ) & person("lives_with_claiming_taxpayer", period)
        # A parent in the same household but another tax unit is another
        # taxpayer, whether or not they could claim the person. Under IRS
        # Publication 596, a person isn't the qualifying child of a taxpayer
        # who isn't required to file and either doesn't file or files only
        # to get a refund of withheld or estimated tax. So the parent counts
        # when their tax unit must file or files to claim a refundable
        # credit. A voluntary return without one might be only for a refund,
        # so it doesn't count.
        tax_unit = person.tax_unit
        files_if_credit = tax_unit(
            "would_file_if_eligible_for_refundable_credit", period
        ) | tax_unit("would_file_taxes_voluntarily", period)
        claims_credit = files_if_credit & (
            tax_unit("income_tax_refundable_credits", period) > 0
        )
        # A parent who is someone else's dependent isn't that unit's taxpayer.
        is_filing_taxpayer = person("is_tax_unit_head_or_spouse", period) & (
            tax_unit("tax_unit_is_required_to_file", period) | claims_credit
        )
        # A known claimant the person didn't live with for more than half the
        # year fails the residence test (IRC 152(c)(1)(B)).
        unit_id = tax_unit("tax_unit_id", period)
        claimant_id = where(
            person("claimed_as_dependent_on_another_return", period),
            person("medicaid_claiming_tax_unit_id", period),
            0,
        )
        lives_with_claimant = person("lives_with_claiming_taxpayer", period)
        unit = tax_unit.reference_entity.members_entity_id
        parent_elsewhere = np.zeros(person.count, dtype=bool)
        for parent in co_resident_parent_indices(person, period):
            found = parent >= 0
            row = np.where(found, parent, 0)
            parent_claims = (claimant_id != 0) & (unit_id[row] == claimant_id)
            parent_elsewhere |= (
                found
                & (unit[row] != unit)
                & is_filing_taxpayer[row]
                & (~parent_claims | lives_with_claimant)
            )
        # IRC 32(c)(3)(B) drops a married person unless the taxpayer can
        # claim them. IRC 32(d)(2)(B) treats some separated people as
        # unmarried, which eitc_marital_eligible tests. Joint filers are
        # excluded below.
        parent_route = (
            parent_elsewhere
            & tax_unit("eitc_marital_eligible", period)
            & ~person("dependent_claimant_filing_exception", period)
        )
        return (claimed_route | parent_route) & meets_age_test & ~joint
