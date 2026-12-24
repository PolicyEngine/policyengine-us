from policyengine_us.model_api import *


class has_child_coverage_for_medicaid_adult_group(Variable):
    value_type = bool
    entity = Person
    label = "Has coverage that satisfies the Medicaid adult group child coverage requirement"
    documentation = (
        "Whether the person, as a child, has Medicaid, Children's Health "
        "Insurance Program, Marketplace or other minimum essential coverage "
        "for a parent's or caretaker relative's eligibility for the Medicaid "
        "adult group (42 CFR 435.119(c)). Modeled Medicaid, CHIP and Basic "
        "Health Program coverage counts when the person is eligible and "
        "takes up; modeled Marketplace coverage counts when the person can "
        "enroll and the tax unit enrolls (enrolls_in_aca_marketplace), so a "
        "tax unit that drops its plan when the price rises, or that gets no "
        "subsidy and does not buy at full price, gives no coverage; reported "
        "coverage inputs count as listed."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.119#p-435.119(c)(1)",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NJ/NJ-13-0011-MM1.pdf#page=16",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.adult.child_coverage
        listed_coverage = add(person, period, p.qualifying_coverage) > 0
        # is_aca_marketplace_enrollee includes a fourth or later child, who is
        # enrolled but pays no age-rated premium, unlike person_receives_aca.
        can_enroll = person("is_aca_marketplace_enrollee", period)
        # Enrollment can need the benchmark premium, the federal credit and
        # every state premium subsidy, so read it only if it can change the
        # answer for someone.
        if not (can_enroll & ~listed_coverage).any():
            return listed_coverage
        enrolls = person.tax_unit("enrolls_in_aca_marketplace", period)
        return listed_coverage | (can_enroll & enrolls)
