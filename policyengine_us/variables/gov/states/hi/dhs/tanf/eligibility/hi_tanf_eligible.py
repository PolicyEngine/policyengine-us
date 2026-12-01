from policyengine_us.model_api import *


class hi_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Hawaii TANF"
    definition_period = MONTH
    reference = (
        # HAR 17-656.1-6 and 17-656.1-15(e), PDF pages 8, 18.
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=8",
        # HAR 17-676-54.1(a), (c) and (d), PDF pages 36-37.
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=36",
        # Hawaii TANF State Plan section 11.1.
        "https://humanservices.hawaii.gov/wp-content/uploads/2024/12/Hawaii_TANF_State_Plan_Signed_Certified-Eff_20231001.pdf#page=22",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )
        gross_income_eligible = spm_unit("hi_tanf_gross_income_eligible", period)
        # NOTE: Hawaii disregards assets since April 18, 2013
        return demographic_eligible & immigration_eligible & gross_income_eligible

    def formula_2010_07_01(spm_unit, period, parameters):
        p = parameters(period)
        tanf = p.gov.states.hi.dhs.tanf
        person = spm_unit.members

        age = person("age", period.this_year)
        secondary_student = person("is_in_secondary_school", period.this_year)
        age_limit = p.gov.hhs.tanf.cash.eligibility.age_limit
        child_eligible = age < where(
            secondary_student, age_limit.student, age_limit.non_student
        )
        pregnancy_eligible = person("is_pregnant", period) & (
            person("current_pregnancy_month", period)
            >= tanf.eligibility.pregnancy_month
        )
        demographic_eligible = spm_unit.any(child_eligible | pregnancy_eligible)
        immigration_eligible = spm_unit.any(
            person("is_citizen_or_legal_immigrant", period.this_year)
        )
        gross_income_eligible = spm_unit("hi_tanf_gross_income_eligible", period)

        enrolled = spm_unit("is_tanf_enrolled", period)
        unit_size = min_(spm_unit("spm_unit_size", period), tanf.max_unit_size)
        standard_of_need = tanf.standard_of_need.amount[unit_size]
        full_standard = np.floor(standard_of_need * tanf.standard_of_assistance.rate)
        continuing_standard = spm_unit("hi_tanf_maximum_benefit", period)
        initial_net_income = spm_unit("hi_tanf_applicant_net_income", period)
        continuing_net_income = spm_unit("hi_tanf_countable_income", period)
        net_income_eligible = where(
            enrolled,
            continuing_net_income <= continuing_standard,
            initial_net_income <= full_standard,
        )
        return (
            demographic_eligible
            & immigration_eligible
            & gross_income_eligible
            & net_income_eligible
        )
