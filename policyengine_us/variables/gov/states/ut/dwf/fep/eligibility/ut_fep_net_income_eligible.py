from policyengine_us.model_api import *


class ut_fep_net_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah TANF under net income test"
    definition_period = MONTH
    reference = (
        # PDF pages 211-212
        "https://rules.utah.gov/wp-content/uploads/uac19_06.pdf#page=211",
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=126",
    )
    defined_for = StateCode.UT

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep
        size = spm_unit("spm_unit_size", period)
        size_capped = min_(size, p.payment_standard.max_unit_size)
        countable_income = spm_unit("ut_fep_countable_income", period)
        return countable_income < p.standard_needs_budget.amount[size_capped]

    def formula_2019_06_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep
        disregard = p.income.deductions.earned_income_disregard
        lookback_months = disregard.recent_receipt_months
        receipt_period = period.offset(-lookback_months).start.period(
            MONTH, lookback_months
        )
        received_recently = (
            spm_unit("is_tanf_enrolled", receipt_period, options=[ADD]) > 0
        )

        # Test 2 applies the earned income disregard to recent recipients.
        earned = add(spm_unit, period, ["ut_fep_earned_income_after_work_expense"])
        net_earned_income = earned * (1 - where(received_recently, disregard.rate, 0))
        unearned = add(spm_unit, period, ["tanf_gross_unearned_income"])
        support_paid = add(spm_unit, period, ["child_support_expense"])
        net_income = net_earned_income + unearned - support_paid

        size = spm_unit("spm_unit_size", period)
        size_capped = min_(size, p.payment_standard.max_unit_size)
        return net_income < p.standard_needs_budget.amount[size_capped]
