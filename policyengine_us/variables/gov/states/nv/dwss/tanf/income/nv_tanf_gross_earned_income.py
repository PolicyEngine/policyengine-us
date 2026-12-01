from policyengine_us.model_api import *


class nv_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Nevada TANF gross earned income after the student exemption"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/tanf/TANF_State_Plan_FINAL__Effective_12.31.20.pdf#page=17",
        # PDF pages 16-17, 44
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-a-700-income.pdf#page=16",
    )
    defined_for = StateCode.NV

    def formula(person, period, parameters):
        return person("tanf_gross_earned_income", period)

    def formula_2020_12_31(person, period, parameters):
        p = parameters(period).gov.states.nv.dwss.tanf.income
        year = period.this_year
        minor_student = (
            person("is_child", year)
            & person("is_tax_unit_dependent", year)
            & person("is_full_time_student", year)
        )

        # The window starts with the first month of assistance in the year.
        # With no reported prior enrollment, start it in the month evaluated.
        window_elapsed = False
        for offset in range(period.start.month - p.student_earnings_exemption_months):
            month = year.first_month.offset(offset, MONTH)
            window_elapsed = window_elapsed | person.spm_unit("is_tanf_enrolled", month)

        exempt = minor_student & np.logical_not(window_elapsed)
        earnings = person("tanf_gross_earned_income", period)
        return where(exempt, 0, earnings)
