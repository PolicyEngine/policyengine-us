from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.is_aca_marketplace_enrollee import (
    in_medicaid_coverage_gap,
)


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
        "subsidy and does not buy at full price, gives no coverage. A child "
        "whose immigration status allows a Marketplace plan but not the "
        "premium tax credit counts when the tax unit takes up Marketplace "
        "coverage and buys at full price "
        "(takes_up_unsubsidized_aca_marketplace), unless a source in "
        "gov.aca.ineligible_coverage applies or the tax unit is in the "
        "Medicaid coverage gap, as for every modeled Marketplace enrollee. "
        "A supplied is_aca_marketplace_enrollee replaces that. Reported coverage inputs count as listed."
    )
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-42/section-435.119#p-435.119(c)(1)",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NJ/NJ-13-0011-MM1.pdf#page=16",
        # Plans at full price without the credit, answer A1.
        "https://www.cms.gov/files/document/guidance-noncitizen-eligibility-aptc-csr-plan-year-2027.pdf#page=2",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.adult.child_coverage
        listed_coverage = add(person, period, p.qualifying_coverage) > 0
        # From 2027 some lawfully present children lose the premium tax credit
        # but may still buy a plan at full price. is_aca_marketplace_enrollee
        # leaves them out, because it follows the credit's status test.
        full_price_only = person(
            "is_aca_marketplace_immigration_status_eligible", period
        ) & ~person("is_aca_ptc_immigration_status_eligible", period)
        enrollment_supplied = has_input_for_period(
            person.simulation, "is_aca_marketplace_enrollee", period
        )
        if not enrollment_supplied and (full_price_only & ~listed_coverage).any():
            p_aca = parameters(period).gov.aca
            has_barring_coverage = add(person, period, p_aca.ineligible_coverage) > 0
            # These territories have no Exchange (42 U.S.C. 18024(d)).
            state_group = person.household("state_group", period)
            groups = state_group.possible_values
            has_exchange = (
                (state_group != groups.GU)
                & (state_group != groups.PR)
                & (state_group != groups.VI)
            )
            buys_at_full_price = person.tax_unit(
                "effective_takes_up_aca", period
            ) & person.tax_unit("takes_up_unsubsidized_aca_marketplace", period)
            in_coverage_gap = in_medicaid_coverage_gap(person, period, parameters)
            listed_coverage = listed_coverage | (
                full_price_only
                & ~has_barring_coverage
                & ~in_coverage_gap
                & has_exchange
                & buys_at_full_price
            )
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
