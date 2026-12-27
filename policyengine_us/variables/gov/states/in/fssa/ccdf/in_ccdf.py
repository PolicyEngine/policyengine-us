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
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=13",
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
        # A part-time voucher pays half of the full-time subsidy, which is the
        # rate less the copay. The manual doesn't say which child's rate a
        # family's copay comes off, so each child bears it in proportion.
        p = parameters(period).gov.states["in"].fssa.ccdf.rates
        part_time = person("in_ccdf_has_part_time_voucher", period)
        voucher_rate = spm_unit.sum(
            rate * where(part_time, p.part_time_voucher_share, 1)
        )
        voucher_share = np.divide(
            voucher_rate,
            maximum_monthly_rate,
            out=np.ones_like(maximum_monthly_rate),
            where=maximum_monthly_rate > 0,
        )
        monthly_copay = spm_unit("in_ccdf_copay", period)
        voucher_subsidy = (maximum_monthly_rate - monthly_copay) * voucher_share
        # Subsidy, copay and any overage add up to the provider's charge.
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        charge_after_copay = pre_subsidy_childcare_expenses - monthly_copay
        return max_(min_(charge_after_copay, voucher_subsidy), 0)
