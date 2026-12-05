from policyengine_us.model_api import *


def compute_medicaid_ltss_irwe_exact64(person, period, parameters):
    """Compute exact float64 monthly IRWE before float32 storage truncation."""

    def _recover_cents(values):
        arr32 = np.asarray(values, dtype=np.float32)
        arr64 = arr32.astype(np.float64)
        rounded = np.round(arr64, 2)
        half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
        return np.where(
            (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
            rounded,
            arr64,
        )

    def _exact64(var_name, target_p):
        raw_vals = person(var_name, target_p)
        res_vals = np.asarray(
            person(f"{var_name}_precision_residual", target_p),
            dtype=np.float32,
        ).astype(np.float64)
        arr32 = np.asarray(raw_vals, dtype=np.float32)
        arr64 = arr32.astype(np.float64)
        return np.where(res_vals != 0.0, arr64 + res_vals, _recover_cents(arr32))

    working = person("medicaid_ltss_irwe_working_when_paid", period)
    monthly = np.maximum(
        np.maximum(
            _exact64("medicaid_ltss_irwe_monthly_payments", period),
            0.0,
        )
        - np.maximum(
            _exact64("medicaid_ltss_irwe_monthly_reimbursements", period),
            0.0,
        )
        - np.maximum(
            _exact64("medicaid_ltss_irwe_monthly_business_expenses", period),
            0.0,
        ),
        0.0,
    )
    expenses = np.zeros(person.count, dtype=np.float64)
    if (working & (monthly > 0.0)).any():
        from policyengine_us.tools.ltss_mn_inputs import (
            compute_medicaid_ltss_gross_earned_effective64,
        )

        ge_cur64, _ = compute_medicaid_ltss_gross_earned_effective64(
            person, period, parameters
        )
        received_earnings = ge_cur64 > 0.0
        expenses = np.where(working & received_earnings, monthly, 0.0)
    # 416.976(e)(2): the allocation begins in the payment month.
    allocation_parameter = parameters.gov.hhs.medicaid.eligibility.long_term_care.financial.federal.irwe.allocation_months
    # A shorter new allocation rule must not truncate older purchases.
    # Future policy values do not extend the current lookback.
    allocation_months = max(
        int(value.value)
        for value in allocation_parameter.values_list
        if value.instant_str <= str(period.start) and value.value is not None
    )
    for months_ago in range(allocation_months):
        paid_month = period.offset(-months_ago)
        # Keep each purchase on the allocation rule in its payment month.
        paid_allocation_months = int(allocation_parameter(paid_month.start))
        allocated = person("medicaid_ltss_irwe_allocate_over_12_months", paid_month)
        paid_while_working = person("medicaid_ltss_irwe_working_when_paid", paid_month)
        net_payment = np.maximum(
            np.maximum(
                _exact64("medicaid_ltss_irwe_nonrecurring_payment", paid_month),
                0.0,
            )
            - np.maximum(
                _exact64("medicaid_ltss_irwe_nonrecurring_reimbursement", paid_month),
                0.0,
            )
            - np.maximum(
                _exact64(
                    "medicaid_ltss_irwe_nonrecurring_business_expenses",
                    paid_month,
                ),
                0.0,
            ),
            0.0,
        )
        allocated_month = allocated & (months_ago < paid_allocation_months)
        applies = paid_while_working & (allocated_month | (months_ago == 0))
        # No earnings history is needed for months with no usable payment.
        if not (applies & (net_payment > 0.0)).any():
            continue
        from policyengine_us.tools.ltss_mn_inputs import (
            compute_medicaid_ltss_gross_earned_effective64,
        )

        ge_paid64, _ = compute_medicaid_ltss_gross_earned_effective64(
            person, paid_month, parameters
        )
        paid_with_earnings = ge_paid64 > 0.0
        deduction = np.where(
            allocated_month,
            net_payment / float(paid_allocation_months),
            net_payment if months_ago == 0 else 0.0,
        )
        expenses = expenses + np.where(
            paid_while_working & paid_with_earnings, deduction, 0.0
        )
    return expenses


class medicaid_ltss_impairment_related_work_expenses(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS monthly impairment-related work expenses"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Derives the monthly expense amount from actual money payments, "
        "reimbursements and business-cost facts. Recurring payments are "
        "deducted in their payment month. A one-time item or service "
        "payment is deducted then, or in twelve equal monthly amounts "
        "beginning then if the person elects allocation. Its payment "
        "month is the monthly input period, allowing separate purchases "
        "in different months to overlap without losing their history. "
        "Reimbursed, available-for-reimbursement and already-deducted "
        "business costs are removed before allocation. Ordinary timing "
        "requires working and receiving earned income in the payment "
        "month. Pre-work, deferred first-paycheck, after-work and special "
        "downpayment timing need additional facts and elections and are "
        "outside this calculation. The reported items or services must "
        "be needed and used for work because of the impairment and meet "
        "reasonable-charge verification; callers report actual payments, "
        "not a qualified or allocated policy amount. Claimant disability, "
        "blindness and age conditions, and the income-budget cap and "
        "exclusion order, are applied separately by derived outputs."
    )
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=5",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-0976.htm",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
    )

    def formula_2026_01_01(person, period, parameters):
        return compute_medicaid_ltss_irwe_exact64(person, period, parameters).astype(
            np.float32
        )
