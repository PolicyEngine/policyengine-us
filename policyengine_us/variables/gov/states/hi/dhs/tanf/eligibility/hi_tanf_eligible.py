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

    def formula_2009_07_01(spm_unit, period, parameters):
        return passes_demographics_and_gross_income(spm_unit, period)

    def formula_2010_02_01(spm_unit, period, parameters):
        enrolled = spm_unit("is_tanf_enrolled", period)
        net = where(
            enrolled,
            spm_unit("hi_tanf_countable_income", period),
            spm_unit("hi_tanf_applicant_net_income", period),
        )
        standard = spm_unit("hi_tanf_payment_standard", period)
        return passes_demographics_and_gross_income(spm_unit, period) & (
            net <= standard
        )


def passes_demographics_and_gross_income(spm_unit, period):
    person = spm_unit.members
    child = person("hi_tanf_child_eligible", period)
    pregnant = person("hi_tanf_pregnant_applicant", period)
    immigrant_eligible = person("is_citizen_or_legal_immigrant", period.this_year)
    pregnancy_only = spm_unit("hi_tanf_pregnancy_only", period)
    demographics = spm_unit.any(child | pregnant)
    immigration = spm_unit.any(
        immigrant_eligible & (~spm_unit.project(pregnancy_only) | pregnant)
    )
    return (
        demographics & immigration & spm_unit("hi_tanf_gross_income_eligible", period)
    )
