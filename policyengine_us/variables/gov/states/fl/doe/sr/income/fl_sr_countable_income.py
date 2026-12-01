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
        # income earned by currently enrolled high school students.
        is_adult = ~person("is_child", period.this_year)
        in_secondary_school = person("is_in_secondary_school", period.this_year)
        earned_sources = p.student_earned_income_sources
        income_per_person = 0
        for source in sources:
            exclude_for_student = in_secondary_school & (source in earned_sources)
            income_per_person = income_per_person + where(
                is_adult & ~exclude_for_student, person(source, period), 0
            )
        return spm_unit.sum(income_per_person)
