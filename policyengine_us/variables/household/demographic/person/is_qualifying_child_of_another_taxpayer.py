from policyengine_us.model_api import *


class is_qualifying_child_of_another_taxpayer(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Is another taxpayer's qualifying child"
    documentation = (
        "Whether the person is a qualifying child of a taxpayer in another "
        "tax unit, which IRC 32(c)(1)(B) bars from the EITC even with a "
        "qualifying child of their own. The model knows the other taxpayer "
        "only through the claim inputs, so the person must be claimable "
        "there and live with that taxpayer for more than half the year. "
        "They must also meet the IRC 152(c)(3) age test and not file a joint "
        "return. A person whose potential claimant meets the filing exception "
        "isn't a qualifying child of that claimant. The relationship test and "
        "the rule that the child be younger than the claimant aren't recorded."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-B",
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
        return (
            person("is_dependent_elsewhere_without_filing_exception", period)
            & person("lives_with_claiming_taxpayer", period)
            & meets_age_test
            & ~joint
        )
