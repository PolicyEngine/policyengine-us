from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.ca.cdss.tanf.cash.eligibility.ca_tanf_has_other_adult import (
    PARENT_AGE_GAP,
    share_parent,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    group_member_indices,
    has_parent_ids,
    linked_child_count,
)


class is_fl_sr_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Activity-eligible for the Florida School Readiness program"
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = "https://www.flsenate.gov/laws/statutes/2025/1002.81"

    def formula(spm_unit, period, parameters):
        # School Readiness activity requirement based on Fla. Stat.
        # 1002.81(14) "working family" (confirmed by the FFY2025-27 CCDF State
        # Plan s. 2.2.2):
        #   (a) single-parent family: the parent works >= 20 hr/wk;
        #   (b) both parents participate, combined >= 40 hr/wk;
        #   (c) two-parent family with one parent exempt from work due to age or
        #       disability: the OTHER parent works >= 20 hr/wk.
        # The age/disability exemption is two-parent-only (c). A single parent
        # who cannot work due to age/disability, two nonworking parents, or any
        # other approved non-work activity (job search/education/training, the
        # 90-day post-unemployment grace per s. 1002.87(5)) is not derivable from
        # employment hours and is captured via meets_ccdf_activity_test below. A
        # child receiving/needing protective services waives the activity
        # requirement directly (State Plan s. 2.2.2.h) via fl_sr_protective_services.
        p = parameters(period).gov.states.fl.doe.sr.eligibility
        person = spm_unit.members
        is_parent = person("is_tax_unit_head_or_spouse", period.this_year)
        # Add dependent co-parents of eligible children. Drop a filer who
        # is a named filer's parent or child only when every eligible child
        # names a filer and no unlinked children could belong to that adult.
        year = period.this_year
        # Use pre-response hours so the test does not move with the
        # policy's own incentive effects (SNAP work-requirement convention).
        hours = person("weekly_hours_worked_before_lsr", year)
        # An explicit answer overrides school attendance only for that person.
        full_time_student = where(
            reported(person, "is_full_time_student", year),
            person("is_full_time_student", year),
            person("is_full_time_college_student", year)
            | person("is_in_k12_school", year)
            | person("is_in_secondary_school", year),
        )
        parents = co_resident_parent_indices(person, year)
        linked_single_ok = False
        linked_pair = False
        own = person("own_children_in_household", year)
        remaining = own - linked_child_count(person, year)
        exhausted = (remaining <= 0) & reported(
            person, "own_children_in_household", year
        )
        partial_pair = False
        answered = reported(person, "is_parent", year)
        declared = answered & person("is_parent", year)
        age = person("age", year)
        adult = person("is_adult", year)
        partner = adult & person("is_unmarried_partner_of_household_head", year)
        couple = (person.marital_unit.nb_persons() == 2) & ~person.marital_unit(
            "is_couple_inferred_from_ages", year
        )
        spouse = person("is_tax_unit_spouse", year) & (
            reported(person, "is_tax_unit_spouse", year)
            | person.tax_unit("tax_unit_roles_supplied", year)
        )
        if np.any(has_parent_ids(person, year) | exhausted | answered):
            child = person("is_fl_sr_child_eligible", period)
            unit = spm_unit.members_entity_id
            named = np.zeros(person.count, dtype=bool)
            names_filer = np.zeros(person.count, dtype=bool)
            for row in parents:
                linked = child & (row >= 0) & (unit[row] == unit)
                named[row[linked]] = True
                names_filer |= linked & is_parent[row]

            named_filer = named & is_parent
            relative = np.zeros(person.count, dtype=bool)
            co_parent = np.zeros(person.count, dtype=bool)
            for row in parents:
                local = (row >= 0) & (unit[row] == unit)
                relative |= local & named_filer[row]
                relative[row[local & named_filer]] = True
                co_parent[row[local & names_filer]] = True

            # Age alone can make a relative look like the filer's spouse.
            # Two distinct parent IDs leave no vacant slot for that adult.
            first_id = person("parent_1_id", year)
            second_id = person("parent_2_id", year)
            both_ids = (first_id != 0) & (second_id != 0) & (first_id != second_id)
            all_named = ~spm_unit.any(child & ~(names_filer & both_ids))
            accounted_for = remaining <= 0
            possible = adult & ~exhausted
            sole = possible & (person.tax_unit.sum(possible) == 1)
            # A reported zero can rule out the inferred head even when the
            # remaining adult has neither a count nor a parent link.
            identified = named_filer | (is_parent & ((remaining > 0) | sole))
            primary = identified
            marital = person.marital_unit.reference_entity.members_entity_id
            tax = person.tax_unit.reference_entity.members_entity_id
            first, second = parents
            # A count left after linked children identifies the only minor.
            # A named absent parent then fills the other slot.
            only_minor = spm_unit.sum(~adult) == 1
            counted = is_parent & (remaining == 1) & spm_unit.project(only_minor)
            absent = spm_unit.project(
                spm_unit.any(
                    child
                    & (
                        ((first_id != 0) & (first < 0))
                        | ((second_id != 0) & (second < 0))
                    )
                )
            )
            non_parent = np.zeros(person.count, dtype=bool)
            married_to_parent = np.zeros(person.count, dtype=bool)
            # A reported count can be exhausted even when no child in
            # care names a parent. A missing count gives no such evidence
            # except for an adult sibling of an identified parent.
            outside = named_filer & spm_unit.project(all_named)
            index = np.arange(person.count)
            for other in group_member_indices(person.spm_unit):
                sibling = share_parent(first_id, second_id, other)
                grandparent = (first[other] == index) | (second[other] == index)
                married = (couple & (marital == marital[other])) | (
                    (tax == tax[other]) & (spouse | spouse[other])
                )
                married_to_parent |= (
                    (other >= 0)
                    & (other != index)
                    & adult
                    & adult[other]
                    & married
                    & identified[other]
                )
                relative |= (
                    (other >= 0) & named_filer[other] & sibling & ~married & adult
                )
                separate = marital != marital[other]
                non_parent |= (
                    (other >= 0)
                    & ~married
                    & adult
                    & (
                        outside[other]
                        | (
                            (tax == tax[other])
                            & is_parent[other]
                            & (other != index)
                            & accounted_for
                            & (
                                (answered & ~declared)
                                | (counted[other] & (grandparent | absent))
                            )
                        )
                        | (identified[other] & exhausted & ~identified)
                        | (
                            primary[other]
                            & ~primary
                            & (tax == tax[other])
                            & separate
                            & sibling
                            & (own == 0)
                        )
                    )
                )

            # A third adult cannot rule out an identified parent's spouse.
            non_parent &= ~married_to_parent
            complete = ~spm_unit.any(child & ~names_filer)
            exclude = spm_unit.project(complete) & ~named & relative & accounted_for
            exclude |= non_parent & ~named
            include = co_parent & person("is_tax_unit_dependent", year)
            # Study counts, but there is no input for study hours.
            student = spm_unit.any(named & full_time_student)
            linked_parents = (is_parent & ~exclude) | include
            # Keep the student proxy, but also allow a sole linked parent
            # to qualify on recorded work alone under (a).
            if np.any(student):
                linked_single_ok = (
                    student
                    & (spm_unit.sum(linked_parents) == 1)
                    & spm_unit.any(linked_parents & (hours >= p.activity_hours_single))
                )
            is_parent = where(spm_unit.project(student), is_parent, linked_parents)
            # An adult child's parent can truthfully answer yes without
            # being the minor's parent. Two direct links below take priority.
            grown_children = linked_child_count(person, year, adult)
            candidates = is_parent & (named | (declared & (grown_children == 0)))
            candidate_gap = 2 * spm_unit.max(age * candidates) - spm_unit.sum(
                age * candidates
            )
            linked_pair = (
                only_minor
                & (spm_unit.sum(candidates) == 2)
                & (
                    spm_unit.any(candidates & partner)
                    | (candidate_gap < PARENT_AGE_GAP)
                )
            )
            # With two filers, a count covering every minor must include
            # the child who names only the other filer. Subtract any
            # grown children already identified by links.
            minors = spm_unit.sum(~adult)
            covers_minors = own - grown_children
            partial_pair = spm_unit.any(child & names_filer & ~both_ids) & spm_unit.any(
                is_parent & ~named & (covers_minors >= spm_unit.project(minors))
            )
            linked_pair |= spm_unit.any(
                child
                & (first >= 0)
                & (second >= 0)
                & (first != second)
                & (unit[first] == unit)
                & (unit[second] == unit)
                & is_parent[first]
                & is_parent[second]
            )
        # Parent IDs are clearer than counts. Only infer a shared child when
        # the two adults' remaining counts cannot fit on distinct minors.
        dependent = adult & person("is_tax_unit_dependent", year)
        filer = adult & person("is_tax_unit_head_or_spouse", year)
        unlinked = ~adult & ~has_parent_ids(person, year)
        home = person.household.reference_entity.members_entity_id
        one_home = (spm_unit.min(home) == spm_unit.max(home)) & (
            spm_unit.nb_persons() == spm_unit.max(person.household.nb_persons())
        )
        # Counts include grown children. Without a partner entry, retain the
        # existing treatment when one adult could be the other's parent.
        # For two adults, twice the older age less both ages is their gap.
        gap = 2 * spm_unit.max(age * adult) - spm_unit.sum(age * adult)
        shared = (
            one_home
            & (spm_unit.sum(adult) == 2)
            & spm_unit.any(filer)
            & (
                (
                    (spm_unit.sum(adult & (remaining > 0)) == 2)
                    & spm_unit.any(unlinked & person("is_fl_sr_child_eligible", period))
                    & (spm_unit.sum(adult * remaining) > spm_unit.sum(unlinked))
                )
                | (partial_pair & (spm_unit.sum(filer) == 2))
            )
            & (spm_unit.any(partner) | (gap < PARENT_AGE_GAP))
            & ~spm_unit.any(adult & full_time_student)
        )
        is_parent = is_parent | (dependent & spm_unit.project(shared))
        # Exempt from work due to age or disability under 1002.81(14)(c).
        # Disability uses is_disabled; age uses the repository-wide senior flag
        # as an approximation. A documented exemption outside these proxies is
        # reachable via meets_ccdf_activity_test.
        is_exempt = person("is_disabled", period.this_year) | person(
            "is_senior", period.this_year
        )
        n_parents = spm_unit.sum(is_parent)
        n_exempt = spm_unit.sum(is_parent & is_exempt)
        # A parent meeting the individual 20-hour/week bar...
        meets_individual = is_parent & (hours >= p.activity_hours_single)
        # ...and a NON-exempt parent meeting it (the working parent in case (c)).
        n_nonexempt_meeting = spm_unit.sum(meets_individual & ~is_exempt)
        combined_parent_hours = spm_unit.sum(hours * is_parent)

        # (a) single parent works >= 20 (no single-parent exemption).
        single_ok = (n_parents == 1) & (spm_unit.sum(meets_individual) >= 1)
        # (b) Require participation from both parents. An age-based tax
        # pairing alone cannot distinguish a co-parent from another relative.
        married = spm_unit.any(
            is_parent
            & (spouse | (couple & person("is_tax_unit_spouse", year)))
            & person.tax_unit.any(is_parent & person("is_tax_unit_head", year))
        )
        pair = (n_parents == 2) & (linked_pair | shared | married)
        # Earnings can indicate work when hours are blank, but add no
        # hours to the total and never override a reported zero.
        paid_without_hours = ~reported(
            person, "weekly_hours_worked_before_lsr", year
        ) & (
            (person("employment_income_before_lsr", year) > 0)
            | (person("self_employment_income_before_lsr", year) > 0)
        )
        # Additional disability evidence preserves the combined-hours
        # result without changing the separate 20-hour exemption test.
        participating = (
            (hours > 0)
            | full_time_student
            | paid_without_hours
            | (person("social_security_disability", year) > 0)
            | person("is_permanently_and_totally_disabled", year)
        )
        # Exempt parents can still work under (b). Retain the previous
        # combined-hours proxy when the family relationship is ambiguous.
        both_active = ~spm_unit.any(is_parent & ~participating)
        two_parent_ok = (
            (n_parents >= 2)
            & where(pair, both_active, n_exempt == 0)
            & (combined_parent_hours >= p.activity_hours_two_parent)
        )
        # (c) two-parent, one parent exempt (age/disability) + the other works
        #     >= 20. This is an alternative to the combined-hours test.
        exemption_ok = (n_parents >= 2) & (n_exempt >= 1) & (n_nonexempt_meeting >= 1)
        fallback = spm_unit("meets_ccdf_activity_test", period.this_year)
        # State Plan s. 2.2.2.h waives the activity requirement for a child who
        # receives or needs protective services.
        protective_services = spm_unit("fl_sr_protective_services", period)
        return (
            single_ok
            | linked_single_ok
            | two_parent_ok
            | exemption_ok
            | fallback
            | protective_services
        )
