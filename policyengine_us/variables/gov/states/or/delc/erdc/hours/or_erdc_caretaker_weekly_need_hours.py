from policyengine_us.model_api import *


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
    )

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        is_caretaker = person("or_erdc_caretaker", period)
        # OAR 414-175-0023(5) sets hours from the caretaker's allowable child
        # care need. We proxy that need with work hours before labor supply
        # responses (avoiding a circular dependency); education, training, and
        # study hours are not separately tracked. For two-caretaker units the
        # OPEN worker guide (p. 435) counts only hours when both caretakers'
        # work or school schedules overlap; we do not track schedules, so we
        # use the lowest caretaker's hours, the maximum possible overlap.
        # Set this variable directly when actual overlapping hours are known.
        weekly_hours = person("weekly_hours_worked_before_lsr", period.this_year)
        # A parent who isn't a tax filer, such as an adult student on her
        # mother's return, may report no work hours. The same guide also counts
        # class hours (p. 435) and study time (p. 438), and they aren't
        # tracked. So a parent who isn't a filer and studies, or reports no
        # hours, doesn't lower the need. Nor does a student with a disability
        # who files a return and reports no work hours. The activity test still
        # decides whether she is available to provide care.
        year = period.this_year
        filer = person("is_tax_unit_head_or_spouse", year)
        student = (
            person("is_full_time_college_student", year)
            | person("is_part_time_college_student", year)
            | person("is_in_secondary_school", year)
        )
        # An excused caretaker without work hours leaves first, so that her zero
        # doesn't replace the hours of the caretaker who works or studies.
        unit = person.spm_unit
        unable_to_care = person("is_disabled", year)
        excused = unable_to_care & (weekly_hours == 0) & (unit.sum(is_caretaker) > 1)
        caretaker = is_caretaker & ~excused
        unable_student = student & unable_to_care & (weekly_hours == 0)
        hours_known = caretaker & (
            (filer & ~unable_student) | ((weekly_hours > 0) & ~student)
        )

        def lowest_hours(counted_caretaker):
            # OAR 414-175-0023(1)(b)(A) excuses a second caretaker who is unable
            # to provide adequate care (proxied by disability, mirroring
            # or_erdc_activity_eligible); drop them from the overlap minimum so
            # a non-working excused caretaker does not collapse the need to
            # zero. The excuse is only for a second caretaker. When everyone
            # counted has a disability, nobody is dropped, so two who both work
            # keep their hours and a lone one is still counted.
            able = counted_caretaker & ~unable_to_care
            counted_caretaker = where(unit.any(able), able, counted_caretaker)
            # Non-caretakers and caretakers left out get infinity so they never
            # lower the need; if nobody is counted, fall back to zero.
            has_counted_caretaker = spm_unit.sum(counted_caretaker) > 0
            lowest_caretaker_hours = spm_unit.min(
                where(counted_caretaker, weekly_hours, np.inf)
            )
            return where(has_counted_caretaker, lowest_caretaker_hours, 0)

        own_hours = lowest_hours(where(unit.any(hours_known), hours_known, caretaker))
        # When a caretaker studies and none in the group has known hours, the
        # hours of the tax filers in the home stand in for school hours, if
        # they are longer.
        studies = spm_unit.any(is_caretaker & student)
        untracked = studies & ~spm_unit.any(hours_known)
        return where(untracked, max_(own_hours, lowest_hours(filer)), own_hours)
