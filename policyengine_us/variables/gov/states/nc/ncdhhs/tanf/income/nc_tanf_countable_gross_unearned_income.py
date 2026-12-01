from policyengine_us.model_api import *


class nc_tanf_countable_gross_unearned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "North Carolina TANF countable gross unearned income"
    unit = USD
    definition_period = MONTH
    set_input = set_input_divide_by_period
    defined_for = StateCode.NC
    reference = (
        "https://www.ncdhhs.gov/efs-wf-06-2025a2/open#page=18",
        # PDF pages 2, 45
        "https://policies.ncdhhs.gov/wp-content/uploads/wf-114_1-2-2024.pdf#page=2",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2071%20-%20adult%20and%20family%20support/subchapter%20w/subchapter%20w%20rules.pdf#page=7",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.tanf
        person = spm_unit.members
        is_child = person("nc_tanf_is_dependent_child", period)
        immigration_eligible = person("nc_tanf_immigration_eligible", period.this_year)
        receives_ssi = person("nc_tanf_receives_ssi", period)
        excluded_child = receives_ssi | ~immigration_eligible
        gross_unearned = add(person, period, p.income.unearned)
        excluded_income = receives_ssi | (is_child & ~immigration_eligible)
        countable_unearned = spm_unit.sum(where(excluded_income, 0, gross_unearned))

        # Child support belongs to the beneficiary. For an adult's report,
        # infer the beneficiary only if there is a single possible child.
        # School and age identify a student beneficiary even in a month
        # when the family reports no Work First enrollment.
        student = person("nc_tanf_is_student_of_continuation_age", period)
        child_beneficiary = is_child | student
        only_child_excluded = (spm_unit.sum(child_beneficiary) == 1) & spm_unit.any(
            child_beneficiary & excluded_child
        )
        exclude_support = where(
            child_beneficiary, excluded_child, spm_unit.project(only_child_excluded)
        )
        child_support = person("child_support_received", period)
        routed_support = person("nc_tanf_child_support_routed_to_iv_d", period)
        direct_support = child_support - min_(
            max_(routed_support, 0), max_(child_support, 0)
        )
        return countable_unearned + spm_unit.sum(
            where(exclude_support, 0, direct_support)
        )
