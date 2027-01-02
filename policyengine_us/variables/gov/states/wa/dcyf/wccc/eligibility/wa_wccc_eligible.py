from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.states.dc.dhs.tanf.dc_tanf_is_assistance_unit_member import (
    PARENT_AGE_GAP,
)
from policyengine_us.variables.gov.states.wa.dcyf.wccc.eligibility.wa_wccc_is_outside_family import (
    named_parents,
    outside_family,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    linked_child_count,
)


def _has_approved_hours(person, period):
    """Whether approved hours establish activity this month.

    Zero rules out this month's authorization through approved hours. A blank
    (-1) can rely on another month because WAC 110-15-0020(2) checks activity
    at application and reapplication.
    """
    name = "wa_wccc_approved_activity_hours"
    hours = person(name, period)
    months = period.this_year.get_subperiods(MONTH)
    some_month = np.maximum.reduce([person(name, month) for month in months]) > 0
    return (hours > 0) | ((hours < 0) & some_month)


def _has_idle_second_parent(spm_unit, period, parameters):
    """Whether an eligible child has a claimed parent without any activity.

    wa_wccc_activity_eligible asks the filer and spouse of each return.
    Matching own-child counts can identify a parent when IDs are missing.
    """
    person = spm_unit.members
    year = period.this_year
    units = spm_unit.members_entity_id
    asked = person("is_tax_unit_head_or_spouse", year)
    child = person("wa_wccc_eligible_child", period)
    first, second = co_resident_parent_indices(person, year)
    named = np.zeros(person.count, dtype=bool)
    # RCW 43.216.814(3) bars asking whether the student's co-parent
    # can provide care. Check the links for each child separately.
    student = person("wa_wccc_high_school_parent", period)
    p = parameters(period).gov.states.wa.dcyf.wccc
    age = person("age", year)
    limit = p.eligibility.income.equivalency_age_limit
    secondary = person("is_in_secondary_school", year)
    waived_student = person.filled_array(False)
    if p.copay.equivalency_waiver_applies:
        # Another person's answer can fill a blank with False. Infer school
        # attendance only where the parent left the corresponding entry blank.
        k12 = where(
            reported(person, "is_in_k12_school", year),
            person("is_in_k12_school", year),
            (age >= 5) & (age <= 17),
        )
        studying = (k12 & ((age >= 14) | secondary)) | (
            ~k12 & secondary & (age <= limit)
        )
        waived_student = student | (
            studying & ~reported(person, "wa_wccc_high_school_parent", period)
        )
        # Imputed attendance alone cannot waive a minor filer's co-parent test.
        waived_student = waived_student & (
            ~asked
            | (age >= 18)
            | secondary
            | reported(person, "is_in_k12_school", year)
            | reported(person, "wa_wccc_high_school_parent", period)
        )
    needs_activity = np.zeros(person.count, dtype=bool)
    for own, other in ((first, second), (second, first)):
        local = child & (own >= 0) & (units[own] == units)
        paired = (other >= 0) & (units[other] == units)
        required = local & ~(paired & waived_student[other])
        needs_activity[own[required]] = True
        pair = required & paired & asked[other]
        named[own[pair]] = True
    # A child of any age naming two parents is accounted for, even if both
    # live elsewhere. Deduct that child only from the named adults' counts.
    minor = person("is_child", year)
    parent_1 = person("parent_1_id", year)
    parent_2 = person("parent_2_id", year)
    both_known = (parent_1 != 0) & (parent_2 != 0) & (parent_1 != parent_2)
    settled = minor & both_known
    open_children = minor & ~settled
    remaining = person("own_children_in_household", year) - linked_child_count(
        person, year, both_known
    )
    # When both adults count every remaining child, infer shared parenthood
    # regardless of work. A count could instead refer to a grown child.
    minors = person.household.sum(open_children)
    counted = ~minor & (minors > 0) & (remaining == minors)
    counted_ages = person.spm_unit.sum(where(counted, age, 0))
    farm_or_practice = asked & (
        (person("farm_operations_income", year) != 0)
        | (person("sstb_self_employment_income", year) != 0)
    )
    # Only the newly recognized work establishes this filer's activity.
    new_only = person.spm_unit.any(
        farm_or_practice
        & ~(
            (person("employment_income", year) > 0)
            | (person("self_employment_income", year) != 0)
            | person("is_full_time_student", year)
            | person("is_in_k12_school", year)
            | person("is_disabled", year)
            | student
        )
    )
    youngest = person.household.min(
        where(~minor & ~counted & ((parent_1 == 0) | (parent_2 == 0)), age, 999)
    )
    # The older adult cannot be the younger one's parent when both
    # of the younger adult's parents are known to live elsewhere.
    parents_elsewhere = both_known & (first < 0) & (second < 0)
    younger_parents_elsewhere = person.spm_unit.any(
        counted & (2 * age < counted_ages) & parents_elsewhere
    )
    shared = (
        person.spm_unit.any(child & open_children)
        & (person.spm_unit.sum(counted) == 2)
        & person.spm_unit.any(counted & asked & ~waived_student)
        & ((abs(2 * age - counted_ages) < PARENT_AGE_GAP) | younger_parents_elsewhere)
        & ~person.spm_unit.any(
            counted & (linked_child_count(person, year, ~minor & ~both_known) > 0)
        )
        & (
            new_only
            | ~person.spm_unit.any(
                counted & ~asked & (age - youngest >= PARENT_AGE_GAP)
            )
        )
    )
    named |= shared & counted
    second_parent = named & ~asked & ~minor
    # WAC 110-15-0015(1)(a)-(b) count the parents and their children. A relative
    # outside the family can't stand in for a parent whom the relative claims.
    outside = outside_family(person, period)
    parent, _ = named_parents(person, period)
    # needs_activity already requires a link from an eligible child.
    # named_parents identifies adults only.
    minor_parent = (age < 18) & ~waived_student
    farm_or_practice_home = person.spm_unit.any(farm_or_practice)
    second_parent |= (
        (person.spm_unit.any(outside) | farm_or_practice_home)
        & (parent | minor_parent)
        & needs_activity
        & ~asked
        & ~outside
    )
    # A single count can identify a co-parent if no other adult could
    # explain it. Without a count, keep the age test even with known IDs.
    head = person("is_tax_unit_head", year)
    head_age = person.tax_unit.sum(where(head, age, 0))
    head_parents_elsewhere = person.tax_unit.any(head & parents_elsewhere)
    counts_child = (
        (remaining > 0) & (remaining <= minors) & (person.household.sum(age >= 18) == 2)
    )
    second_parent |= (
        new_only
        & ~asked
        & ~minor
        & ~outside
        & ((person("own_children_in_household", year) == 0) | counts_child)
        & person.spm_unit.any(child & ((parent_1 == 0) | (parent_2 == 0)))
        & (
            (abs(age - head_age) < PARENT_AGE_GAP)
            | (counts_child & head_parents_elsewhere)
        )
    )
    # A minor who denies student-parent status cannot qualify again from
    # age-imputed K-12 attendance or the full-time status it implies.
    denied_school = (
        minor_parent
        & reported(person, "wa_wccc_high_school_parent", period)
        & ~student
        & ~reported(person, "is_in_k12_school", year)
    )
    # The entries of work, training, study or a condition that rules out care
    # that are read here keep the aid, and so does a home that reports the
    # activity test as met.
    may_qualify = (
        (person("employment_income", year) > 0)
        | (person("self_employment_income", year) != 0)
        | (person("sstb_self_employment_income", year) != 0)
        | (person("farm_operations_income", year) != 0)
        | (person("partnership_self_employment_net_earnings", year) != 0)
        | (person("weekly_hours_worked_before_lsr", year) > 0)
        | (person("hours_worked_last_week", year) > 0)
        | (person("monthly_hours_worked", year) > 0)
        | (person("weeks_worked", year) > 0)
        | person("is_self_employed", year)
        | person("is_federal_work_study_participant", year)
        | (person("weekly_snap_work_program_hours", year) > 0)
        | (person("medicaid_community_engagement_work_program_hours", year) > 0)
        | person("is_snap_workfare_participant", year)
        # Keep the annual check for work programs other than TANF.
        | any_month(
            person, year, ["is_in_work_program", "is_snap_work_program_participant"]
        )
        # WAC 110-15-0020(2)(a) and 0040. TANF compliance establishes
        # activity this month unless the parent reports zero approved hours.
        | (
            person("is_complying_with_tanf_work_requirements", period)
            & (person("wa_wccc_approved_activity_hours", period) != 0)
        )
        | _has_approved_hours(person, period)
        # Full-time status does not extend the equivalency age limit.
        | (
            person("is_full_time_student", year)
            & (
                ~secondary
                | (age <= limit)
                | (~person.spm_unit.any(outside) & ~farm_or_practice_home)
            )
            & (~denied_school | reported(person, "is_full_time_student", year))
        )
        | person("is_full_time_college_student", year)
        # WAC 110-15-0045(1)(e)(ii) asks for work or work-study beside part-time
        # courses. Do not extend the existing part-time-only allowance to
        # families qualifying through a farm, practice or excluded relative.
        | (
            person("is_part_time_college_student", year)
            & ~person.spm_unit.any(outside)
            & ~farm_or_practice_home
        )
        | person("four_year_college_student", year)
        | person("technical_institution_student", year)
        | person("is_snap_work_incentive_student", year)
        | person("is_snap_employment_training_student", year)
        | person("is_snap_employment_training_or_work_incentive_student", year)
        | (person("is_in_k12_school", year) & ~denied_school)
        # Apply the RCW 43.216.814(2) limit in farm or practice homes and when
        # a relative is excluded. K-12 qualifies above.
        | (
            secondary
            & (
                (age <= limit)
                | (~person.spm_unit.any(outside) & ~farm_or_practice_home)
            )
        )
        | person("is_disabled", year)
        | person("is_permanently_and_totally_disabled", year)
        | person("is_severely_disabled", year)
        | person("is_incapable_of_self_care", year)
        | student
    )
    activity_reported = spm_unit("meets_ccdf_activity_test", year)
    return spm_unit.any(second_parent & ~may_qualify) & ~activity_reported


class wa_wccc_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Washington Working Connections Child Care"
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0005",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0015",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0020",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0023",
        "https://app.leg.wa.gov/wac/default.aspx?cite=110-15-0045",
        "https://app.leg.wa.gov/RCW/default.aspx?cite=43.216.814",
    )

    def formula(spm_unit, period, parameters):
        # RCW 43.216.802(7) bars considering the citizenship status of either
        # the applicant (parent) or the child, so no immigration check applies.
        has_eligible_child = add(spm_unit, period, ["wa_wccc_eligible_child"]) > 0
        income_eligible = spm_unit("wa_wccc_income_eligible", period)
        asset_eligible = spm_unit("is_ccdf_asset_eligible", period.this_year)
        activity_eligible = spm_unit("wa_wccc_activity_eligible", period)
        standard_path = income_eligible & asset_eligible
        # WAC 110-15-0023(2)(a): HGP families bypass the asset limit and
        # standard income tier. WAC 110-15-0023(2)(b) restricts HGP to
        # income strictly under 85% SMI (the smi_limit returns 85% SMI
        # when the household is homeless).
        is_hgp_eligible = spm_unit("wa_wccc_hgp_eligible", period)
        comparison = spm_unit("wa_wccc_income_limit_comparison", period)
        p = parameters(period).gov.states.wa.dcyf.wccc.eligibility.income
        hgp_path = is_hgp_eligible & p.homeless_smi_limit_applies & (comparison < 0)
        # WAC 110-15-0020(2)(a), in effect since April 26, 2019. The model
        # applies it to whole months. Homeless families stay as they are:
        # WAC 110-15-0005(1)(c) names 110-15-0023 as another way in.
        if (period.start.year, period.start.month) >= (2019, 5):
            idle = (
                _has_idle_second_parent(spm_unit, period, parameters) & ~is_hgp_eligible
            )
            activity_eligible = activity_eligible & ~idle
        return has_eligible_child & activity_eligible & (standard_path | hgp_path)
