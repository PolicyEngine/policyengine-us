from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._claiming_tax_unit import (
    _sum_by_positive_id,
    medicaid_external_claimed_sum,
)
from policyengine_us.variables.gov.states._newest_entry import newest_entry
from policyengine_us.variables.household.demographic.person.is_qualifying_relative_dependent import (
    meets_qualifying_relative_tests,
    unclaimable_unrelated_person,
)


class is_aca_tax_family_member(Variable):
    value_type = bool
    entity = Person
    label = "Member of the premium tax credit tax family"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#c-1-D",
        "https://uscode.house.gov/us/usc/t26/s152/#b-1",
        "https://uscode.house.gov/us/usc/t26/s152/#d-1-B",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-1#d_2",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-2#b_3",
        "https://www.irs.gov/pub/irs-prior/i8962--2025.pdf#page=8",
        "https://www.irs.gov/pub/irs-prior/p501--2025.pdf#page=11",
    )
    documentation = (
        "Whether the person is in an applicable taxpayer's family for the "
        "premium tax credit (Form 8962 line 1, tax family size). 26 CFR "
        "1.36B-1(d)(2) defines the family as the taxpayer, both spouses on a "
        "joint return, 'except for individuals who qualify as a dependent of "
        "another taxpayer', plus the dependents the taxpayer claims. A filer "
        "(is_aca_filer: a head or spouse, including one inferred to complete "
        "the roles) who can be claimed on another return "
        "(claimable_as_dependent_on_another_return, whether or not claimed) "
        "is not a member; on a joint return the other spouse still is. Such a "
        "return claims no dependents (IRC 152(b)(1)) unless the would-be "
        "claimant meets the refund-only filing exception (Publication 501, "
        "Dependent Taxpayer Test). No credit is allowed to someone another "
        "taxpayer can claim (IRC 36B(c)(1)(D)), so a return whose every filer "
        "can be claimed has no applicable taxpayer and no family for the "
        "credit. Another taxpayer can claim a married person who files a "
        "joint return only if the couple files it 'only to claim a refund of "
        "income tax withheld or estimated tax paid' (Publication 501, Joint "
        "Return Test); its Example 3 holds that a joint return filed to claim "
        "the American opportunity credit is not one. The model takes "
        "claimable_as_dependent_on_another_return as given and does not test "
        "this. is_aca_filer completes an absent or partial set "
        "of head/spouse roles to identify one filer, or two on a joint "
        "return, using age and supplied dependency hints without an adult-age "
        "cutoff. Explicit roles are "
        "needed when ages cannot distinguish filers from dependents. A "
        "dependent on a return with an applicable taxpayer is a member even if "
        "another taxpayer could also claim them: this return claims them. "
        "A child whose claim the custodial parent released belongs to the "
        "other parent's tax family for this credit. "
        "A listed relative aged 24 or older with employer coverage or Medicare "
        "who fails the section 152 tests is outside the family. A relative "
        "without such coverage stays in the family because the model cannot "
        "calculate a second credit for them."
    )

    def formula(person, period, parameters):
        filer = person("is_aca_filer", period)
        claimable, can_claim = aca_filer_claims(person, period)
        excluded = unclaimable_unrelated_person(
            person, period, parameters
        ) | unclaimable_relative_with_own_cover(person, period, parameters)
        dependent_member = (
            person.tax_unit.reference_entity.project(can_claim) & ~excluded
        )
        released = newest_entry(
            person, "eitc_dependency_claim_released", period
        ) & ~person("is_tax_unit_head_or_spouse", period)
        dependent_member = dependent_member & ~released
        return where(filer, ~claimable, dependent_member)


def unclaimable_relative_with_own_cover(person, period, parameters):
    """Listed relatives whom the return can't claim and who can't get the credit.

    From 24 on, section 152 allows the claim only with less gross income than
    the exemption amount, or for someone permanently and totally disabled.
    Cover at work or Medicare bars the credit for the person either way, so
    leaving the family takes no credit of their own away.
    """
    # The test of who must file has no amounts before 2015, so 2014, the
    # credit's first year, stays as it was.
    if period.start.year < 2015:
        return person.filled_array(False)
    student_limit = parameters(period).gov.irs.dependent.ineligible_age.student
    listed = (
        person("is_tax_unit_dependent", period)
        & (person("age", period) >= student_limit)
        & (person.marital_unit.nb_persons() == 1)
    )
    if not listed.any():
        return listed
    # These answers leave open whose dependent the person is. Social Security
    # and the Railroad Retirement Board both pay for disabilities that can keep
    # a person claimable at any age under section 152(c)(3)(B).
    unsettled = (
        person("is_disabled", period)
        | (person("social_security_disability", period) > 0)
        | (person("railroad_disability_benefits", period) > 0)
        | person("claimed_as_dependent_on_another_return", period)
        | person("medicaid_has_known_claiming_tax_unit", period)
    )
    candidate = (
        listed
        & (person("has_esi", period) | person("is_medicare_eligible", period))
        & ~unsettled
    )
    if not candidate.any():
        return candidate
    return (
        candidate
        & ~person("is_irs_qualifying_child", period)
        & ~meets_qualifying_relative_tests(person, period, parameters)
    )


def claimed_in_other_tax_unit(person, period):
    """Whether the credit counts the person in another known tax unit.

    The test of who must file has no amounts before 2015. It tests a couple
    together (IRC 6012(f)(2)) only where they are listed as dependents. A listed
    dependent whom another tax unit claims still counts where they are listed. So
    a tax unit that claims anybody with a sign of a spouse, or lists a dependent
    whom another one claims, has no linked people at all.
    """
    claiming = person("medicaid_claiming_tax_unit_id", period)
    positive = (claiming > 0) & (period.start.year >= 2015)
    if not positive.any():
        return positive
    own_id = person.tax_unit("tax_unit_id", period)
    known = person("medicaid_has_known_claiming_tax_unit", period)
    elsewhere = known & (claiming != own_id)
    signs = medicaid_external_claimed_sum(
        person, period, claiming, has_sign_of_spouse(person, period)
    )
    listed_elsewhere = _sum_by_positive_id(
        claiming, own_id, elsewhere & ~person("is_aca_filer", period)
    )
    return elsewhere & (signs == 0) & (listed_elsewhere == 0)


def has_sign_of_spouse(person, period):
    """Whether an entry or the person's own return points to a spouse."""
    filer = person("is_aca_filer", period)
    status = person.tax_unit("filing_status", period)
    couple_return = (
        (status == status.possible_values.JOINT)
        | (status == status.possible_values.SEPARATE)
        | (person.tax_unit.sum(filer) > 1)
    )
    return (
        (person.marital_unit.nb_persons() == 2)
        | person("is_separated", period)
        | person("is_separated_under_decree", period)
        | (filer & couple_return)
    )


def aca_filer_claims(person, period):
    """Identify claimable filers and returns allowed to claim dependents."""
    filer = person("is_aca_filer", period)
    claimable = person("claimable_as_dependent_on_another_return", period)
    elsewhere = person("is_dependent_elsewhere_without_filing_exception", period)
    linked = filer & claimed_in_other_tax_unit(person, period)
    if linked.any():
        claimable = claimable | linked
        elsewhere = elsewhere | (
            linked & ~person("dependent_claimant_filing_exception", period)
        )
    unit = person.tax_unit.reference_entity
    can_claim = unit.any(filer & ~claimable) & ~unit.any(filer & elsewhere)
    return claimable, can_claim
