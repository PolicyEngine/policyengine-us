from policyengine_us.model_api import *


class nv_tanf_gross_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Nevada TANF gross earned income after the student exemption"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/tanf/TANF_State_Plan_FINAL__Effective_12.31.20.pdf#page=17",
        # PDF pages 16-17, 44, 50
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/eligibility/eligibility--payments/chapter-a-700-income.pdf#page=16",
    )
    defined_for = StateCode.NV

    def formula(person, period, parameters):
        return nv_tanf_earnings_without_business_losses(person, period)

    def formula_2020_12_31(person, period, parameters):
        p = parameters(period).gov.states.nv.dwss.tanf.income
        year = period.this_year
        minor_student = person("nv_tanf_is_dependent_child", period) & person(
            "is_full_time_student", year
        )

        # The window starts with the first month of assistance in the year.
        # With no reported prior enrollment, start it in the month evaluated.
        window_elapsed = False
        for offset in range(period.start.month - p.student_earnings_exemption_months):
            month = year.first_month.offset(offset, MONTH)
            window_elapsed = window_elapsed | person.spm_unit("is_tanf_enrolled", month)

        exempt = minor_student & np.logical_not(window_elapsed)
        earnings = nv_tanf_earnings_without_business_losses(person, period)
        return where(exempt, 0, earnings)


def nv_tanf_earnings_without_business_losses(person, period):
    earnings = person("tanf_gross_earned_income", period)
    simulation = person.simulation
    holder = simulation.get_holder("tanf_gross_earned_income")
    if period in holder.get_input_periods(simulation.branch_name):
        return max_(earnings, 0)

    # The federal TANF aggregate includes these signed nonfarm amounts.
    business_losses = min_(person("self_employment_income_before_lsr", period), 0)
    business_losses += min_(person("sstb_self_employment_income_before_lsr", period), 0)
    return max_(earnings - business_losses, 0)
