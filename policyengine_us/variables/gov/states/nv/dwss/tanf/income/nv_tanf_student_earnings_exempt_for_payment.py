from policyengine_us.model_api import *


class nv_tanf_student_earnings_exempt_for_payment(Variable):
    value_type = bool
    entity = Person
    label = "Nevada TANF student earnings excluded from the payment budget"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        # PDF pages 16-17
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-a-700-income.pdf#page=16"
    )

    def formula_2020_12_31(person, period, parameters):
        year = period.this_year
        full_time = person("is_full_time_student", year)
        secondary_school = person("is_in_secondary_school", year) | person(
            "is_in_k12_school", year
        )
        p = parameters(period).gov.states.nv.dwss.tanf.income
        ongoing = person.spm_unit("is_tanf_enrolled", period.last_month)
        part_time_exempt = (
            ~ongoing
            & secondary_school
            & (
                person("weekly_hours_worked", year)
                < p.student_earnings_work_hours_limit
            )
        )
        dependent_child = person("nv_tanf_is_dependent_child", period)
        return dependent_child & (full_time | part_time_exempt)
