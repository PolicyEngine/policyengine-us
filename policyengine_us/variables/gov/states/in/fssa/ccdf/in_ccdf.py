from policyengine_us.model_api import *


class in_ccdf(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    label = "Indiana CCDF benefit amount"
    definition_period = MONTH
    defined_for = "in_ccdf_eligible"
    reference = (
        # PDF pages 44-45.
        "https://www.in.gov/fssa/carefinder/files/CCDF-Policy-Manual.pdf#page=44",
        "https://www.in.gov/fssa/carefinder/files/CCDF-Provider-Manual.pdf#page=14",
    )
    documentation = (
        "The model pools child care expenses and reimbursement caps. It "
        "applies one voucher minimum to an enrolled unit with positive "
        "capped expenses below its copay, starting with the October 4, 2026 "
        "manual edition and prorating that October by calendar days."
    )

    def formula(spm_unit, period, parameters):
        # The subsidy is the lesser of the provider charge and the maximum
        # reimbursement rate, minus the monthly copay.
        # The family pays directly for any charge above the reimbursement rate.
        # The expense cap pools the per-child maximum rates across the unit
        # (the MA / RI / AK child care subsidy convention); childcare expenses
        # are a single SPM-unit input, so we don't cap each child's charges
        # separately at the moment.
        maximum_monthly_rate = add(spm_unit, period, ["in_ccdf_max_rate_per_child"])
        pre_subsidy_childcare_expenses = spm_unit(
            "spm_unit_pre_subsidy_childcare_expenses", period
        )
        capped_expenses = min_(pre_subsidy_childcare_expenses, maximum_monthly_rate)
        monthly_copay = spm_unit("in_ccdf_copay", period)
        subsidy = max_(capped_expenses - monthly_copay, 0)

        # Use the minimum starting with the effective date of the cited manual.
        effective_date = date(2026, 10, 4)
        days_with_minimum = (period.stop.date - effective_date).days + 1
        month_share = np.clip(days_with_minimum, 0, period.days) / period.days
        rates = parameters(period.stop).gov.states["in"].fssa.ccdf.rates
        monthly_minimum = (
            rates.minimum_voucher_subsidy
            * (WEEKS_IN_YEAR / MONTHS_IN_YEAR)
            * month_share
        )
        enrolled = spm_unit("is_in_ccdf_enrolled", period)
        copay_exceeds_subsidy = (capped_expenses > 0) & (
            monthly_copay > capped_expenses
        )
        return where(enrolled & copay_exceeds_subsidy, monthly_minimum, subsidy)
