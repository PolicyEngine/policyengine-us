from policyengine_us.model_api import *


class hi_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Hawaii TANF standard of assistance for the payment month"
    definition_period = MONTH
    reference = (
        # PDF pages 7–8.
        "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7",
    )
    defined_for = StateCode.HI

    unit = USD

    def formula_2009_07_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.standard_of_assistance
        person = spm_unit.members
        work_eligible = person("hi_tanf_work_eligible_person", period)
        minor_parent = person("hi_tanf_independent_minor_parent", period)
        adult = (
            (person("age", period.this_year) >= 18)
            & ~person("hi_tanf_child_eligible", period)
        ) | minor_parent
        student_parent = minor_parent & person("is_full_time_student", period.this_year)
        member = person("hi_tanf_income_member", period)
        work_household = spm_unit.any(work_eligible & member)
        has_other_adult = spm_unit.any(adult & member & ~student_parent)
        established = spm_unit("is_tanf_enrolled", period) & (
            spm_unit("hi_tanf_full_months_received", period)
            >= p.full_months_before_reduction
        )
        reduced = established & work_household & has_other_adult
        need = spm_unit("hi_tanf_standard_of_need", period)
        full = np.floor(np.round(need * p.rate, 2))
        return where(reduced, spm_unit("hi_tanf_maximum_benefit", period), full)

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.standard_of_assistance
        return np.floor(spm_unit("hi_tanf_standard_of_need", period) * p.rate)
