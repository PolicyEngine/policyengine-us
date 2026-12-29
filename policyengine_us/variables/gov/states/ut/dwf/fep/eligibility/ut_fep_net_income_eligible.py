from policyengine_us.model_api import *


class ut_fep_net_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Utah TANF under net income test"
    definition_period = MONTH
    reference = (
        "https://rules.utah.gov/wp-content/uploads/uac09_03.pdf#page=270",
        # PDF pages 125-126
        "https://rules.utah.gov/wp-content/uploads/b20220915.pdf#page=125",
    )
    defined_for = StateCode.UT

    def formula_2008_01_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep
        size = spm_unit("spm_unit_size", period)
        size_capped = min_(size, p.payment_standard.max_unit_size)
        countable_income = spm_unit("ut_fep_countable_income", period)
        return countable_income < p.standard_needs_budget.amount[size_capped]

    def formula_2009_03_01(spm_unit, period, parameters):
        p = parameters(period).gov.states.ut.dwf.fep
        disregard = p.income.deductions.earned_income_disregard
        lookback_months = disregard.recent_receipt_months
        receipt_period = period.offset(-lookback_months).start.period(
            MONTH, lookback_months
        )
        person = spm_unit.members
        received_recently = (
            person("ut_fep_received_payment", receipt_period, options=[ADD]) > 0
        )

        history_complete = person("ut_fep_payment_history_complete", period)
        # Only a complete, empty lookback establishes nonreceipt. For unknown
        # history retain the prior model's deduction without imputing a payment.
        confirmed_nonrecipient = history_complete & ~received_recently

        # Convert each input to cents before arithmetic. The disregard can leave
        # a half cent, which still counts when applying the strict net limit.
        earned = person("ut_fep_earned_income_after_work_expense", period)
        earned_cents = np.rint(100 * earned.astype(np.float64))
        net_earned_cents = where(
            confirmed_nonrecipient, earned_cents, earned_cents * (1 - disregard.rate)
        )
        unearned = person("tanf_gross_unearned_income", period)
        support_paid = person("ut_fep_child_support_paid", period)
        net_income_cents = spm_unit.sum(
            net_earned_cents
            + np.rint(100 * unearned.astype(np.float64))
            - np.rint(100 * support_paid.astype(np.float64))
        )

        size = spm_unit("spm_unit_size", period)
        size_capped = min_(size, p.payment_standard.max_unit_size)
        budget = p.standard_needs_budget.amount[size_capped]
        return net_income_cents < np.rint(budget.astype(np.float64) * 100)
