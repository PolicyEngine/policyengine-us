from policyengine_us.model_api import *


class va_tanf_childcare_deduction(Variable):
    value_type = float
    entity = SPMUnit
    label = "VA TANF childcare deduction"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VA
    reference = (
        "https://www.dss.virginia.gov/media/vdss/benefit-programs/documents/tanfview/tanf/Chapter-300---Need-and-Amount-of-Assistance.pdf#page=53",
        "https://www.ecfr.gov/current/title-45/subtitle-B/chapter-II/part-233/section-233.20",
    )

    def formula(spm_unit, period, parameters):
        # Per VA TANF Manual section 305.3 item 5, the disregard covers care
        # of each child or incapacitated adult in the assistance unit.
        p = parameters(period).gov.states.va.dss.tanf.income.deductions.dependent_care
        person = spm_unit.members
        age = person("age", period.this_year)
        dependent = person("is_tax_unit_dependent", period)
        # The manual's operative condition is incapacity ("Incapacitated
        # Adult/Child Care Disregard"), supported by a Medical Evaluation
        # form or established by receipt of SSDI or SSI.
        incapacitated_adult = person("is_adult", period) & person(
            "is_incapable_of_self_care", period.this_year
        )
        care_recipient = dependent | incapacitated_adult
        childcare_expenses = spm_unit("childcare_expenses", period)
        adult_care_expenses = add(spm_unit, period, ["care_expenses"])
        caretaker = person("is_adult", period) & ~care_recipient
        hours = person("weekly_hours_worked_before_lsr", period.this_year)
        earnings = person("tanf_gross_earned_income", period)
        # The weekly threshold is documented from December 2022. A zero
        # threshold keeps the full-time schedule for earlier months.
        full_time_hours = getattr(p, "full_time_weekly_hours", 0)
        # Count positive earnings with zero reported hours as full-time.
        # One full-time caretaker qualifies the unit for the full-time cap.
        full_time = (hours >= full_time_hours) | ((hours == 0) & (earnings > 0))
        part_time = (hours > 0) & ~full_time
        use_part_time_cap = spm_unit.any(caretaker & part_time) & ~spm_unit.any(
            caretaker & full_time
        )
        full_time_cap = p.full_time.calc(age)
        cap = where(
            spm_unit.project(use_part_time_cap),
            getattr(p, "part_time", full_time_cap),
            full_time_cap,
        )
        max_deduction = spm_unit.sum(cap * care_recipient)
        return min_(childcare_expenses + adult_care_expenses, max_deduction)
