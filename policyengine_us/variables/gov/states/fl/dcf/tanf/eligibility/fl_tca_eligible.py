from policyengine_us.model_api import *


class fl_tca_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Florida TCA eligible"
    definition_period = MONTH
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0414/Sections/0414.095.html",
        "https://www.myflfamilies.com/services/public-assistance/temporary-cash-assistance",
    )
    defined_for = StateCode.FL

    def formula(spm_unit, period, parameters):
        members = spm_unit.members
        p = parameters(period).gov.states.fl.dcf.tanf.eligibility
        age_limit = p.age_limit
        is_student = members("is_in_secondary_school", period)
        is_child = members("age", period.this_year) < where(
            is_student, age_limit.student, age_limit.non_student
        )

        pregnancy_month = members("current_pregnancy_month", period)
        has_verified_work_restriction = members(
            "fl_tca_has_verified_pregnancy_work_restriction", period
        )
        pregnancy_eligible = members("is_pregnant", period) & (
            (pregnancy_month >= p.pregnancy_month)
            | (
                has_verified_work_restriction
                & (pregnancy_month >= p.pregnancy_month_with_work_restriction)
            )
        )
        demographic_eligible = spm_unit.any(is_child | pregnancy_eligible)

        # Use federal immigration eligibility (at least one citizen or qualified immigrant)
        immigration_eligible = (
            add(spm_unit, period.this_year, ["is_citizen_or_legal_immigrant"]) > 0
        )

        # Must pass both income tests
        gross_income_eligible = spm_unit("fl_tca_gross_income_eligible", period)
        net_income_eligible = spm_unit("fl_tca_net_income_eligible", period)

        # Must pass resource test
        resource_eligible = spm_unit("fl_tca_resources_eligible", period)

        return (
            demographic_eligible
            & immigration_eligible
            & gross_income_eligible
            & net_income_eligible
            & resource_eligible
        )
