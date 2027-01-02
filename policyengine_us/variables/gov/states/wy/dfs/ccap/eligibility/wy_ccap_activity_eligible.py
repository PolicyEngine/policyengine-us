from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.household.demographic.person._parent_links import (
    PARENT_AGE_GAP,
    co_resident_parent_indices,
    household_member_indices,
    identified_parent,
    is_parent_of_child_in_spm_unit,
    linked_child_count,
)


def _idle_second_parents(spm_unit, period, asked, hours, age_limit):
    """Idle parents identified by a pair of links or an unambiguous count.

    Section 505 puts brothers and sisters and their parents in one unit, so a
    child without care days counts only beside a brother or sister in care.
    """
    year = period.this_year
    person = spm_unit.members
    units = spm_unit.members_entity_id
    child = person("wy_ccap_eligible_child", period) & ~person(
        "is_in_foster_care", period
    )
    second = np.zeros(person.count, dtype=bool)
    rows = co_resident_parent_indices(person, year)
    in_care = child & (person("childcare_attending_days_per_month", year) > 0)
    needs_care = np.zeros(person.count, dtype=bool)
    for row in rows:
        needs_care[row[in_care & (row >= 0)]] = True
    for own, other in (rows, rows[::-1]):
        pair = child & (own >= 0) & (other >= 0)
        pair = pair & (units[own] == units) & (units[other] == units)
        pair = pair & asked[other] & (needs_care[own] | needs_care[other])
        second[own[pair]] = True
    # A count names no particular child. Use it only if every child at
    # home could bring this adult into the unit under §§505 and 701.C.
    count = "own_children_in_household"
    counted = reported(person, count, year) & (person(count, year) > 0)
    if np.any(counted):
        # Under §505.B a separate family's child does not establish a
        # relationship to the child in care. Named children of any age
        # use up the count, but a direct link to care still counts.
        remaining = person(count, year) - linked_child_count(person, year)
        minor = person("is_child", year)
        age = person("age", year)
        young = age < age_limit
        alternatives = np.zeros(person.count, dtype=int)
        first, last = rows
        both_named = (person("parent_1_id", year) != 0) & (
            person("parent_2_id", year) != 0
        )
        # A child naming only an absent parent still has an open slot
        # for the idle adult, just like a child with no parent IDs.
        unlinked = ~in_care & ~both_named & (first < 0) & (last < 0)
        index = np.arange(person.count)
        care_at_home = np.zeros(person.count, dtype=bool)
        for member in household_member_indices(person):
            # An unlinked child outside care can explain the count, even
            # after reaching adulthood. Use the usual age-gap assumption
            # for grown residents, never to override a supplied link.
            alternatives += (
                (member >= 0)
                & (member != index)
                & unlinked[member]
                & (minor[member] | (age - age[member] >= PARENT_AGE_GAP))
            )
            at_home = (member >= 0) & minor[member]
            care_at_home |= at_home & in_care[member]
            other_parents = (
                both_named[member] & (first[member] != index) & (last[member] != index)
            )
            possible = (
                (units[member] == units)
                & child[member]
                & (young[member] | in_care[member])
                & ~other_parents
            )
            counted &= ~at_home | possible
        second |= counted & care_at_home & (needs_care | (remaining > alternatives))
    return second & ~asked & _idle_adults(spm_unit, period, hours)


def _idle_adults(spm_unit, period, hours):
    person = spm_unit.members
    year = period.this_year
    # These entries leave open whether the parent takes part in an approved
    # activity or is excused: study, training, pay without hours, a disability,
    # and reported POWER receipt, which another home's is_tanf_enrolled hides.
    unsettled = spm_unit.project(spm_unit("receives_tanf", period))
    for name in (
        "is_full_time_student",
        "is_full_time_college_student",
        "is_part_time_college_student",
        "is_in_secondary_school",
        "four_year_college_student",
        "technical_institution_student",
        "is_disabled",
        "is_severely_disabled",
        "is_permanently_and_totally_disabled",
        "is_incapable_of_self_care",
    ):
        unsettled = unsettled | person(name, year)
    for name in ("is_in_work_program", "is_snap_work_program_participant"):
        unsettled = unsettled | person(name, period)
    for name in (
        "weekly_snap_work_program_hours",
        "medicaid_community_engagement_work_program_hours",
        "medicaid_community_engagement_less_than_half_time_education_hours",
        "employment_income_before_lsr",
        "self_employment_income_before_lsr",
        "sstb_self_employment_income_before_lsr",
        "farm_operations_income",
    ):
        unsettled = unsettled | (person(name, year) != 0)
    adult = ~person("is_child", year)
    return adult & (hours == 0) & ~unsettled


class wy_ccap_activity_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Activity eligible for Wyoming Child Care, Purchase of Service"
    definition_period = MONTH
    defined_for = StateCode.WY
    reference = (
        "https://rules.wyo.gov/DownloadFile.aspx?source_id=24638&source_type_id=81&doc_type_id=110&include_meta_data=Y&file_type=pdf&filename=24638.pdf&token=189087205215053222164006221008072207044097222254",  # Wyo. Admin. Rules, DFS, Child Care - Purchase of Service, Ch. 1 §8(e)(i)(C)-(E), (I), §9(g)(ii), eff. 05/07/2025 (PDF pp. 16-17, 24)
        "https://dfs.wyo.gov/about/policy-manuals/child-care-subsidy-policy-manual/",  # Wyoming DFS Child Care Subsidy Policy Manual §1101.E (PDF p. 1)
    )

    def formula(spm_unit, period, parameters):
        # Rules Ch. 1 §8(e)(i)(C), (D): every caretaker (parent and spouse)
        # must participate in an approved activity, generally for the same
        # hours; Wyoming sets no minimum-hours floor for employment or
        # education, so any work hours qualify. §8(e)(i)(E): when one
        # caretaker is disabled and unable to care for the child, the other
        # caretaker's employment qualifies the unit (is_disabled proxies the
        # medical-verification requirement we don't track). POWER recipients
        # meet the POWER work requirement, itself an approved activity
        # (Manual §502). meets_ccdf_activity_test is a fallback input for
        # approved activities not individually modeled: employment training,
        # education and high school equivalency, SNAP E&T, temporary job
        # search (three months at up to 20 hours per week), and sleep time
        # between shifts. §8(e)(i)(I): self-employment outside the home
        # counts as employment for this test, with no minimum-hours floor.
        # Rules §9(g)(ii) / Manual §1101.E cap a self-employed caretaker's
        # authorized care hours at monthly net self-employment income
        # divided by the federal minimum wage (before the earned income
        # disregard); authorized hours are not computed here — care hours
        # are supplied through the childcare_hours_per_day input that
        # drives the part-day or full-day rate (wy_ccap_day_length).
        # An eligible child in care, or a sibling, who names a caretaker and
        # another adult parent in the unit brings that parent into the test.
        # This applies from September 2025 under Manual §701.C.
        person = spm_unit.members
        # Rules Ch. 1 §6(f) lets a minor parent apply on their own behalf,
        # and §8(e)(i)(K) qualifies a minor parent living with their own
        # caretakers when all of them participate in an approved activity.
        # Supplied roles can identify a minor as a head or spouse. Filing
        # alone while living with an adult does not establish care and
        # control of a child. Minor parents count regardless of tax role.
        year = period.this_year
        is_minor = person("is_child", year)
        is_minor_parent = is_minor & identified_parent(person, year)
        is_head_or_spouse = person("is_tax_unit_head_or_spouse", year)
        hours = person("weekly_hours_worked_before_lsr", year)
        disabled = person("is_disabled", year)
        # Manual §701.C requires both parents to participate. Preserve the
        # activity test when tax roles omit an idle, nonexempt adult parent.
        omitted_idle_parent = (
            ~is_minor
            & ~is_head_or_spouse
            & is_parent_of_child_in_spm_unit(
                person, year, person("wy_ccap_eligible_child", period)
            )
            & (hours == 0)
            & ~disabled
        )
        minor_filing_alone = (
            is_minor
            & (person.tax_unit.nb_persons() == 1)
            & person.spm_unit.any(person("is_adult", year))
            & ~person.spm_unit.any(omitted_idle_parent)
        )
        is_caretaker = (is_head_or_spouse & ~minor_filing_alone) | is_minor_parent
        working = is_caretaker & (hours > 0)
        waived = is_caretaker & disabled
        idle = is_caretaker & ~working & ~waived
        # Manual section 701.C (September 2025) asks both parents who live with
        # the child, whoever claims whom as a dependent.
        if (period.start.year, period.start.month) >= (2025, 9):
            p = parameters(period).gov.states.wy.dfs.ccap.eligibility
            idle = idle | _idle_second_parents(
                spm_unit, period, is_caretaker, hours, p.child_age_limit
            )
        # Every non-disabled caretaker must work, and at least one caretaker
        # must work, so a unit whose only caretakers are idle and disabled
        # does not qualify through the disability exception.
        # §505.B keeps a separate parent's activity decision with their child.
        idle &= ~person("wy_ccap_separate_idle_parent", period)
        every_able_caretaker_works = spm_unit.sum(idle) == 0
        any_caretaker_works = spm_unit.sum(working) > 0
        work_eligible = every_able_caretaker_works & any_caretaker_works
        tanf_enrolled = spm_unit("is_tanf_enrolled", period)
        fallback = spm_unit("meets_ccdf_activity_test", year)
        return work_eligible | tanf_enrolled | fallback
