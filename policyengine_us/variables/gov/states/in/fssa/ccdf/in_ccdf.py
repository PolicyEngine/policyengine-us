from policyengine_us.model_api import *


class in_ccdf(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Indiana CCDF benefit amount"
    definition_period = MONTH
    defined_for = "in_ccdf_eligible"
    reference = (
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=36",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=44",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=14",
    )

    def formula(spm_unit, period, parameters):
        # The subsidy is the lesser of the provider charge and the maximum
        # reimbursement rate, minus the monthly copay.
        # The family pays directly for any charge above the reimbursement rate.
        # The expense cap pools the per-child maximum rates across the unit
        # (the MA / RI / AK child care subsidy convention); childcare expenses
        # are a single SPM-unit input, so we don't cap each child's charges
        # separately at the moment.
        person = spm_unit.members
        rate = person("in_ccdf_max_rate_per_child", period)
        maximum_monthly_rate = spm_unit.sum(rate)
        monthly_copay = spm_unit("in_ccdf_copay", period)
        # The copay comes off the youngest child's rate first, then the next
        # youngest's. What is left of a rate is that child's full-time subsidy,
        # and a part-time voucher pays half of it.
        p = parameters(period).gov.states["in"].fssa.ccdf
        unpaid_share = person("in_ccdf_has_part_time_voucher", period) * (
            1 - p.rates.part_time_voucher_share
        )
        youngest_first = person.get_rank(
            spm_unit, person("age_in_month", period), condition=rate > 0
        )
        copay_left = monthly_copay
        part_time_reduction = 0
        for rank in range(int(youngest_first.max()) + 1):
            is_ranked = youngest_first == rank
            child_rate = spm_unit.sum(rate * is_ranked)
            child_copay = min_(copay_left, child_rate)
            child_unpaid_share = spm_unit.sum(unpaid_share * is_ranked)
            part_time_reduction += (child_rate - child_copay) * child_unpaid_share
            copay_left = copay_left - child_copay
        voucher_subsidy = maximum_monthly_rate - monthly_copay - part_time_reduction
        # Subsidy, copay and any overage add up to the provider's charge.
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        charge_after_copay = pre_subsidy_childcare_expenses - monthly_copay
        subsidy = max_(min_(charge_after_copay, voucher_subsidy), 0)
        # Manual §2.6 keeps the pooled case active only on strict excess.
        capped_expenses = min_(pre_subsidy_childcare_expenses, maximum_monthly_rate)
        minimum = p.copay.minimum_weekly_subsidy * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        # A part-time voucher pays half of the minimum too. The model keeps one
        # minimum per family, so a full-time voucher in the family decides it.
        voucher_share = spm_unit.max(where(rate > 0, 1 - unpaid_share, 0))
        return where(
            (capped_expenses > 0) & (monthly_copay > capped_expenses),
            min_(minimum, capped_expenses) * voucher_share,
            subsidy,
        )
