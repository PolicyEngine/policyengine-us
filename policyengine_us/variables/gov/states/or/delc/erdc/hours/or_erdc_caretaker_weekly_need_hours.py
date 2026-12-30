from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class or_erdc_caretaker_weekly_need_hours(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    unit = "hour"
    label = "Oregon ERDC caretaker weekly child care need hours"
    defined_for = StateCode.OR
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=414-175-0023",
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=435",
        "https://sharedsystems.dhsoha.state.or.us/DHSForms/Served/de2818.pdf#page=437",
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        # OAR 414-175-0023(5) sets hours from the caretaker's allowable child
        # care need. We proxy that need with work hours before labor supply
        # responses (avoiding a circular dependency), and with the fewest school
        # hours that a college student's status shows. For two-caretaker units the
        # OPEN worker guide (p. 435) counts only hours when both caretakers'
        # work or school schedules overlap; we do not track schedules, so we
        # use the lowest caretaker's hours, the maximum possible overlap.
        # Set this variable directly when actual overlapping hours are known.
        year = period.this_year
        unit = person.spm_unit
        work_hours = person("weekly_hours_worked_before_lsr", year)
        works = work_hours > 0
        filer = person("is_tax_unit_head_or_spouse", year)
        unable_to_care = person("is_disabled", year)

        def lowest_hours(hours, counted, nobody=0):
            # Everyone else gets infinity so they never lower the need.
            lowest = spm_unit.min(where(counted, hours, np.inf))
            return where(spm_unit.any(counted), lowest, nobody)

        # The work hours of the tax filers at home. OAR 414-175-0023(1)(b)(A)
        # excuses a second caretaker who is unable to provide adequate care
        # (proxied by disability, mirroring or_erdc_activity_eligible). The
        # excuse is only for a second caretaker, so a lone filer still counts.
        def lowest_able_hours(counted):
            several = unit.sum(counted) > 1
            return lowest_hours(work_hours, counted & ~(several & unable_to_care))

        filer_hours = lowest_able_hours(filer)
        # The age limits have no value before the first modeled year, so the
        # caretakers of an eligible child can't be told.
        if period.start.year < FIRST_MODELED_YEAR:
            return filer_hours
        is_caretaker = person("or_erdc_caretaker", period)

        # The same guide also counts class hours (p. 435) and study time
        # (p. 438). It adds study time to the need before the need is rounded up
        # to 20 or 40 hours. OAR 414-175-0023(5)(a)(D) adds it to the 20 or 40
        # hours, and we follow the guide. Class hours aren't entries, but full
        # time and part time each imply a minimum. The guide (p. 437) covers
        # students without jobs in both one- and two-caretaker families.
        p = parameters(period).gov.states["or"].delc.erdc
        full_time = person("is_full_time_college_student", year)
        part_time = person("is_part_time_college_student", year) & ~full_time
        school_hours = (
            full_time * p.hours.school.full_time + part_time * p.hours.school.part_time
        )
        somebody_works = unit.any(works & (filer | is_caretaker))
        # Don't backdate this allowance before OAR 414-175-0023 took effect.
        school_only = (
            (period.start >= (2023, 7, 1))
            & is_caretaker
            & ~unable_to_care
            & (work_hours == 0)
        )
        # A part-time student who does not file or has a disability can
        # limit overlapping care to her class and study time when someone
        # works. Without work we do not infer a need from her status alone.
        school_counts = (filer & (works | school_only) & (full_time | part_time)) | (
            part_time & (~filer | unable_to_care) & somebody_works
        )
        weekly_hours = work_hours + school_counts * school_hours
        # Other students don't lower the need when they aren't filers or have a
        # disability. Nor does a parent who isn't a filer and reports no hours.
        # The activity test still decides whether she is available to provide
        # care.
        other_student = (
            person("is_in_secondary_school", year) | full_time | part_time
        ) & ~school_counts
        # An excused caretaker leaves first, so that her zero doesn't replace the
        # hours of the caretaker who works or studies. The rule excuses only a
        # caretaker who does neither, so a caretaker with a disability who works
        # keeps her hours, even when they are the shorter ones.
        several_caretakers = unit.sum(is_caretaker) > 1
        excused = unable_to_care & (weekly_hours == 0) & several_caretakers
        caretaker = is_caretaker & ~excused
        hours_known = caretaker & (
            (filer & ~(other_student & unable_to_care))
            | ((weekly_hours > 0) & ~other_student)
        )
        own_hours = lowest_hours(
            weekly_hours, where(unit.any(hours_known), hours_known, caretaker)
        )
        # A student can have more class hours than the fewest. The need then lies
        # between own_hours and the hours of the caretakers who don't study, and
        # the tax filers' hours count when they are in between.
        without_students = lowest_hours(
            weekly_hours, hours_known & ~school_counts, np.inf
        )
        # A part-time student has fewer than 12 class hours, so there is also a
        # highest number of hours that she can have.
        most_part_time = lowest_hours(
            work_hours + p.hours.school.part_time_most,
            hours_known & school_counts & part_time,
            np.inf,
        )
        own_hours = where(
            spm_unit.any(hours_known & school_counts),
            min_(
                max_(filer_hours, own_hours),
                min_(without_students, most_part_time),
            ),
            own_hours,
        )
        # When a caretaker studies and none in the group has known hours, the
        # hours of the tax filers in the home stand in for school hours, if
        # they are longer than the fewest.
        stand_in = where(
            filer_hours > 0,
            max_(filer_hours, lowest_hours(work_hours + school_hours, caretaker)),
            0,
        )
        no_known_hours = spm_unit.any(is_caretaker & other_student) & ~spm_unit.any(
            hours_known
        )
        group_hours = where(no_known_hours, max_(own_hours, stand_in), own_hours)

        # Where family entries leave the group unclear, the work hours of
        # all tax filers count, those of a student of 18 included. When all of
        # several have a disability, these are zero. Then the need is only
        # certain, however the entries are read, when each child in paid care is
        # on the return of a caretaker who works, no other parent at home is free
        # to provide care, and the income is below the limit for two, the lowest
        # that a new applicant can face. The income is the highest of any reading:
        # the earnings of a parent who doesn't file count too, and nobody's loss
        # lowers it.
        filing = filer & is_caretaker
        member = person("or_erdc_filing_group_member", period)
        parent = member & person("is_parent", year)
        income = p.income.countable_income
        earned = add(person, period, income.earned_sources)
        counted = person("or_erdc_countable_earned_income", period)
        other_income = add(person, period, income.sources) - counted
        highest_income = spm_unit.sum(
            member * max_(other_income + earned * (is_caretaker | parent), 0)
        )
        units = unit.reference_entity.members_entity_id
        paid_care = person("or_erdc_eligible_child", period) & (
            person("pre_subsidy_childcare_expenses", period) > 0
        )
        own_filer_works = person.tax_unit.max(where(filing & works, units, -1)) == units
        free_parent = parent & ~(filer | unable_to_care | works | full_time | part_time)
        month = period.start.month
        update_month = p.income.limit_update_month or month
        months_since_update = (month - update_month) % MONTHS_IN_YEAR
        limit_date = period.first_month.start.offset(-months_since_update, MONTH)
        state_group = spm_unit.household("state_group_str", year)
        monthly_fpg = fpg(2, state_group, limit_date, parameters) / MONTHS_IN_YEAR
        lowest_limit = np.ceil(monthly_fpg * p.income.fpl_rate.initial)
        need_shown = (
            spm_unit("or_erdc_family_entered", period)
            & ~spm_unit.any(filing & ~unable_to_care)
            & ~spm_unit.any((paid_care & ~own_filer_works) | free_parent)
            & (highest_income < lowest_limit)
            & ~spm_unit("or_erdc_categorically_eligible", period)
        )
        # A parent who works but doesn't file then counts beside the caretakers,
        # with her fewest school hours when she studies.
        other_parent = parent & ~filer
        shown_hours = lowest_hours(
            work_hours + other_parent * school_hours, (filing | other_parent) & works
        )
        unclear_hours = where(need_shown, shown_hours, lowest_able_hours(filing))
        # With no family entries, count a working filer with a disability
        # when another filer studies. Each filer's own work and school hours
        # limit the possible overlap (OPEN worker guide, pp. 435-438).
        if period.start >= (2023, 7, 1):
            student = filing & (full_time | part_time)
            another_studies = unit.sum(student) > student
            working_with_student = works & another_studies
            able_filers = filing & ~(
                (unit.sum(filing) > 1) & unable_to_care & ~working_with_student
            )
            include_school = ~unable_to_care | working_with_student
            unclear_hours = where(
                spm_unit("or_erdc_family_entered", period),
                unclear_hours,
                lowest_hours(work_hours + include_school * school_hours, able_filers),
            )
        unclear = spm_unit("or_erdc_filing_group_unclear", period)
        return where(unclear & spm_unit.any(filing), unclear_hours, group_hours)
