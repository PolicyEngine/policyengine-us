from policyengine_us.model_api import *


class ut_fep_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah Family Employment Program"
    definition_period = MONTH
    reference = (
        "https://le.utah.gov/xcode/Title35A/Chapter3/C35A-3-P3_1800010118000101.pdf#page=1",
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=212",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        demographic_eligible = spm_unit("is_demographic_tanf_eligible", period)
        income_eligible = spm_unit("ut_fep_income_eligible", period)
        resource_eligible = spm_unit("ut_fep_resources_eligible", period)
        return demographic_eligible & income_eligible & resource_eligible

    def formula_2008(spm_unit, period, parameters):
        # Test 3 applies from the first modeled payment standard.
        eligible = ut_fep_eligible.formula(spm_unit, period, parameters)
        countable_income = spm_unit("ut_fep_countable_income", period)
        payment_standard = spm_unit("ut_fep_payment_standard", period)
        return eligible & (countable_income <= payment_standard)

    def formula_2010_07_01(spm_unit, period, parameters):
        eligible = ut_fep_eligible.formula_2008(spm_unit, period, parameters)
        p = parameters(period).gov
        person = spm_unit.members
        age = person("age", period.this_year)
        is_student = person("is_in_secondary_school", period)
        age_limits = p.hhs.tanf.cash.eligibility.age_limit
        child_eligible = age < where(
            is_student, age_limits.student, age_limits.non_student
        )

        pregnant = person("is_pregnant", period.this_year)
        pregnancy_month = person("current_pregnancy_month", period)
        min_month = p.states.ut.dwf.fep.eligibility.min_pregnancy_month
        third_trimester = pregnant & (pregnancy_month >= min_month)

        # A family relying on pregnancy for demographic eligibility needs a
        # parent in the third trimester.
        pregnancy_route_eligible = ~spm_unit.any(pregnant) | spm_unit.any(
            child_eligible | third_trimester
        )
        return eligible & pregnancy_route_eligible
