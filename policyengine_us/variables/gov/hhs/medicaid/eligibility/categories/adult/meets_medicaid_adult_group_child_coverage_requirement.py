from policyengine_us.model_api import *
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    linked_child_count,
)


class meets_medicaid_adult_group_child_coverage_requirement(Variable):
    value_type = bool
    entity = Person
    label = "Meets the Medicaid adult group child coverage requirement"
    documentation = (
        "42 CFR 435.119(c): a parent or other caretaker relative living with "
        "a child under the state's age limit qualifies for the adult group "
        "only if each such child has Medicaid, Children's Health Insurance "
        "Program, Marketplace or other minimum essential coverage. The "
        "parents are the people a co-resident child's parent ids name, "
        "whoever claims the child; the head and spouse of a tax unit also "
        "count as the caretakers of its dependents in their home, and of one "
        "entered alone or away at school without a co-resident parent. People "
        "who are not a parent or caretaker of such a child meet the requirement."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.119#c",
        "https://www.law.cornell.edu/cfr/text/42/435.4",
        "https://uscode.house.gov/us/usc/t42/s1396a/#k-3",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/NJ/NJ-13-0011-MM1.pdf#page=16",
    )

    def formula(person, period, parameters):
        p = parameters(
            period
        ).gov.hhs.medicaid.eligibility.categories.adult.child_coverage
        state = person.household("state_code_str", period)
        # 42 CFR 435.119(c)(1) reaches a parent or caretaker relative "living
        # with a dependent child if the child is under the age specified in
        # paragraph (c)(2)". The (c)(2) age (19, or the state's 20 or 21)
        # applies, not the 42 CFR 435.4 dependent-child age of under 18,
        # which would leave (c)(2) without effect; New Jersey's S32 page
        # reads "a child under the age specified" and 42 U.S.C. 1396a(k)(3)
        # "a child who is under 19 years of age (or such higher age as the
        # State may have elected)". The 435.4 deprivation test does not
        # apply either.
        under_age = person("age", period) < p.age_limit[state]
        # Two relationships identify the parent or caretaker relative.
        # - Parent ids: a child's parent_1_id and parent_2_id name the
        #   parents the child lives with, whoever claims the child. 42 CFR
        #   435.4 lists claiming the child as a tax dependent as something
        #   that "may, but is not required to" indicate the caretaker, so
        #   a 19- or 20-year-old who files their own return still counts
        #   for the parents they name.
        # - Tax unit: the head and spouse are the caretakers of their
        #   dependents who live with them, the parent group's proxy. Without
        #   parent ids this is the only relationship known, and a child who
        #   files their own return is not counted.
        in_care = person("is_child_of_medicaid_caretaker", period)
        is_dependent = person("is_tax_unit_dependent", period)
        is_filer = person("is_tax_unit_head_or_spouse", period) & ~is_dependent

        home = person.household.reference_entity.members_entity_id
        # A dependent entered alone in a household is away at school. With no
        # other parent there, the claim rests on living with the filer (26
        # U.S.C. 152(c)(1)(B)), absences at school included (IRS Pub. 501).
        # An adult full-time student may share housing at school. A parent
        # named in that home is evidence of residence there instead.
        first, second = co_resident_parent_indices(person, period)
        away_at_school = (
            (person("age", period) >= 18)
            & person("is_full_time_student", period)
            & (first < 0)
            & (second < 0)
        )
        away = (person.household.nb_persons() == 1) | away_at_school

        def lives_with_any(children):
            # A dependent on the return can live in another home.
            claimed_child = in_care & children
            claims = np.zeros(person.count, dtype=bool)
            for member in group_member_indices(person.tax_unit):
                at_home = (home[member] == home) | away[member]
                claims |= (member >= 0) & claimed_child[member] & at_home
            is_named = linked_child_count(person, period, children) > 0
            return (is_filer & claims) | is_named

        if not lives_with_any(under_age).any():
            return np.ones(person.count, dtype=bool)

        # A child's Medicaid, CHIP, Basic Health Program and Marketplace
        # status each depend on medicaid_category, which evaluates the adult
        # group, and so this requirement, for everyone. They are computed in
        # a private branch where the requirement is met. That changes nothing
        # for a child with no child of their own. A child who is also a
        # parent, such as a 20-year-old living at home with a baby, is read
        # as meeting their own requirement, so their adult group coverage
        # counts for their parent even when the baby has no coverage.
        #
        # The branch also sets the premium that decides whether the child's
        # tax unit buys a Marketplace plan. A child whose tax unit has no
        # parent under this requirement faces the same premium either way. A
        # child in a parent's tax unit is priced here without that parent,
        # who has Medicaid in the branch. That tax unit may buy a plan with
        # the parent on it but not for the child alone. If no other child
        # bars the parent, neither answer is then stable: Medicaid for the
        # parent would end the child's plan, and with it the parent's
        # eligibility. The requirement is not met, so no parent gets Medicaid
        # on the strength of a plan that their Medicaid would end.
        #
        # A co-resident second parent who files a separate return gets the
        # branch's answer too. They then fail the requirement although the
        # child ends up on a plan with the first parent, and although their
        # own Medicaid would not change that plan. Judging them on the final
        # plan would take a second branch.
        simulation = person.simulation
        branch_name = (
            f"{simulation.branch_name}_medicaid_adult_group_child_coverage_{period}"
        )
        with temporary_override_branch(
            simulation,
            branch_name,
            period,
            {
                "meets_medicaid_adult_group_child_coverage_requirement": np.ones(
                    person.count, dtype=bool
                )
            },
        ) as branch:
            # A microsimulation branch returns a weighted series; the parent
            # id lookup indexes with a plain array.
            covered = np.asarray(
                branch.calculate("has_child_coverage_for_medicaid_adult_group", period)
            )

        # Every child under the age counts, including one eligible for none
        # of Medicaid, CHIP or the Marketplace, as 42 CFR 435.119(c)(1), the
        # state plan S32 page and CMS (77 FR 17146-47) read it. The project
        # lead ruled on 2026-11-15 to follow the regulation where it
        # conflicts with 42 U.S.C. 1396a(k)(3), which reaches only a child
        # "who is eligible for medical assistance".
        return ~lives_with_any(under_age & ~covered)
