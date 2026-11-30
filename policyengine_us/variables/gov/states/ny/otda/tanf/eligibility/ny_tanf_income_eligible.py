from policyengine_us.model_api import *


class ny_tanf_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "New York TANF income eligible"
    definition_period = MONTH
    defined_for = StateCode.NY
    reference = (
        "https://otda.ny.gov/policy/directives/1997/ADM/97_ADM-23.pdf#page=3",
        "https://otda.ny.gov/policy/directives/2022/ADM/22-ADM-11.pdf#page=2",
        "https://dos.ny.gov/system/files/documents/2023/02/020123.pdf#page=22",
        "https://dos.ny.gov/system/files/documents/2023/05/051023.pdf#page=28",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ny.otda.tanf

        deduction = p.income.earned_income_deduction
        lookback_months = deduction.prior_receipt_months

        # Current recipients and applicants with recent receipt use the percentage disregard.
        # A zero lookback uses the percentage disregard for all households.
        use_percent_disregard = spm_unit("is_tanf_enrolled", period) | (
            lookback_months == 0
        )
        for months_ago in range(1, lookback_months + 1):
            use_percent_disregard = use_percent_disregard | spm_unit(
                "is_tanf_enrolled", period.offset(-months_ago, MONTH)
            )

        # The initial needs test uses the work expense disregard for each earner.
        gross_earned = spm_unit.members("tanf_gross_earned_income", period)
        earned_after_work_expense = spm_unit.sum(max_(gross_earned - deduction.flat, 0))
        unearned_income = add(spm_unit, period, ["tanf_gross_unearned_income"])
        income_for_needs_test = where(
            use_percent_disregard,
            spm_unit("ny_tanf_countable_income", period),
            earned_after_work_expense + unearned_income,
        )
        need_standard = spm_unit("ny_tanf_need_standard", period)
        needs_test_eligible = income_for_needs_test < need_standard

        # Gross income test (only applies pre-October 2022)
        gross_income_eligible = spm_unit("ny_tanf_gross_income_eligible", period)

        return where(
            p.reform_2022.in_effect,
            needs_test_eligible,
            gross_income_eligible & needs_test_eligible,
        )
