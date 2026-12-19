from policyengine_us.model_api import *


class sd_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for South Dakota TANF"
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Statutes/28-7A-2.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A05.html",
        # PDF pages 4-5
        "https://dss.sd.gov/docs/economicassistance/tanf/TANFStatePlan.pdf#page=4",
    )
    defined_for = StateCode.SD

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        return demographic_eligible & _meets_other_criteria(spm_unit, period)

    def formula_1997_09_01(spm_unit, period, parameters):
        p = parameters(period).gov.hhs.tanf.cash.eligibility.age_limit
        age = spm_unit.members("age", period.this_year)
        in_secondary_school = spm_unit.members(
            "is_in_secondary_school", period.this_year
        )
        age_limit = where(in_secondary_school, p.student, p.non_student)
        has_dependent_child = spm_unit.any(age < age_limit)
        return has_dependent_child & _meets_other_criteria(spm_unit, period)


def _meets_other_criteria(spm_unit, period):
    immigration_eligible = (
        add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
    )
    income_eligible = spm_unit("sd_tanf_income_eligible", period)
    resources_eligible = spm_unit("sd_tanf_resources_eligible", period)

    return immigration_eligible & income_eligible & resources_eligible
