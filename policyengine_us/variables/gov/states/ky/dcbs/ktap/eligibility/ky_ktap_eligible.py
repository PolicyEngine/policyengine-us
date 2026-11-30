from policyengine_us.model_api import *


class ky_ktap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Kentucky K-TAP"
    definition_period = MONTH
    reference = (
        # PDF pages 6, 12-13
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13744/document.engrossed.pdf#page=6",
        # PDF pages 1-2
        "https://apps.legislature.ky.gov/law/kar/downloads/docs/13743/document.engrossed.pdf#page=1",
    )
    defined_for = StateCode.KY

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        income_eligible = spm_unit("ky_ktap_income_eligible", period)
        resource_eligible = spm_unit("ky_ktap_resource_eligible", period)
        return demographic_eligible & income_eligible & resource_eligible

    def formula_2023_02_16(spm_unit, period, parameters):
        eligible = ky_ktap_eligible.formula(spm_unit, period, parameters)
        countable_income = spm_unit("ky_ktap_countable_income", period)
        standard_of_need = spm_unit("ky_ktap_standard_of_need", period)
        payment_maximum = spm_unit("ky_ktap_payment_maximum", period)
        rate = parameters(period).gov.states.ky.dcbs.ktap.benefit.rate
        # A unit with no countable income receives the payment maximum.
        return (
            eligible
            & (countable_income < standard_of_need)
            & (payment_maximum > 0)
            & ((countable_income == 0) | (rate > 0))
        )

    def formula_2023_03_16(spm_unit, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        person = spm_unit.members
        age = person("age", period.this_year)
        is_student = person("is_in_secondary_school", period.this_year)
        age_limit = where(is_student, p.student, p.non_student)
        has_child = spm_unit.any(age < age_limit)
        return has_child & ky_ktap_eligible.formula_2023_02_16(
            spm_unit, period, parameters
        )
