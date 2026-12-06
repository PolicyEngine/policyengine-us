from policyengine_us.model_api import *


class fl_sr_countable_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Florida School Readiness countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.FL
    reference = (
        "https://www.flsenate.gov/laws/statutes/2025/1002.81",
        "https://www.elcduval.org/wp-content/uploads/2025/07/Rule-6M-4.400_Frequently-Asked-Questions.pdf#page=1",
        "https://flrules.elaws.us/fac/6m-4.200",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.fl.doe.sr.income
        sources = p.sources
        person = spm_unit.members
        # Fla. Stat. 1002.81(7) counts gross income from adults and excludes
        # earnings of students who meet both enrollment requirements.
        is_adult = ~person("is_child", period.this_year)
        enrollment = person("fl_sr_school_enrollment", period)
        school = enrollment.possible_values
        is_disabled = person("is_disabled", period.this_year)
        qualifying_enrollment = (enrollment == school.HIGH_SCHOOL) | (
            is_disabled & (enrollment == school.OTHER_SCHOOL)
        )
        qualifying_student = qualifying_enrollment & person(
            "fl_sr_student_history_qualifies", period
        )
        earned_sources = p.student_earned_income_sources
        income_per_person = 0
        for source in sources:
            exclude_for_student = qualifying_student & (source in earned_sources)
            income_per_person = income_per_person + where(
                is_adult & ~exclude_for_student, person(source, period), 0
            )
        return spm_unit.sum(income_per_person)
