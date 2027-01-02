from policyengine_us.model_api import *
from policyengine_us.variables.gov.fcc.lifeline.lifeline_first_month import (
    coverage_start,
)


def full_year_lifeline(spm_unit, period):
    """Annual equivalent for estimating cost without a billing schedule."""
    amount = spm_unit("lifeline", period).astype(np.float64)
    if not amount.any() or has_input_for_period(
        spm_unit.simulation, "lifeline", period
    ):
        return amount
    months = MONTHS_IN_YEAR + 1 - coverage_start(spm_unit, period)
    return amount * MONTHS_IN_YEAR / months


class meets_acp_income_limit(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Household income meets the ACP poverty guideline limit"
    reference = "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title47-section1752&edition=prelim"

    def formula_2022(spm_unit, period, parameters):
        limit = parameters(period).gov.fcc.acp.fpg_limit
        return spm_unit("fcc_fpg_ratio", period) <= limit


def monthly_broadband_cost(spm_unit, period, month):
    # Count only exact inputs. A carried-forward stock is not another bill.
    simulation = spm_unit.simulation
    variable = "fcc_monthly_broadband_cost"
    if has_input_for_period(simulation, "broadband_cost_after_lifeline", period):
        net = spm_unit("broadband_cost_after_lifeline", period).astype(np.float64)
        without_bills = estimate = max_(net, 0) / MONTHS_IN_YEAR
    else:
        cost = spm_unit("broadband_cost", period).astype(np.float64)
        annualized = full_year_lifeline(spm_unit, period)
        # Keep the net estimate for reconstructing a partial billing schedule.
        without_bills = estimate = max_(cost - annualized, 0) / MONTHS_IN_YEAR
        if annualized.any() and not has_input_for_period(
            simulation, "lifeline", period
        ):
            before = (annualized > 0) & (
                month.start.month < coverage_start(spm_unit, period)
            )
            # ACP defaults to January in the freeze year, even for late SNAP.
            if period.start.year == 2024:
                before &= spm_unit("meets_acp_income_limit", period)
            without_bills = where(before, cost / MONTHS_IN_YEAR, estimate)
    entered_total = 0
    entered_count = 0
    positive_count = 0
    bill = -1
    for billing_month in period.get_subperiods(MONTH):
        if not has_input_for_period(simulation, variable, billing_month):
            continue
        value = spm_unit(variable, billing_month).astype(np.float64)
        amount = where(value >= 0, np.round(value, 2), -1)
        entered_total = entered_total + max_(amount, 0)
        entered_count = entered_count + (amount >= 0)
        positive_count = positive_count + (amount > 0)
        if billing_month == month:
            bill = amount

    if not np.any(entered_count):
        return without_bills

    annual_cost = spm_unit("broadband_cost", period).astype(np.float64)
    lifeline = spm_unit("lifeline", period).astype(np.float64)
    # Some homes enter only the yearly cost after Lifeline.
    annual_cost = where(
        (annual_cost <= 0) & (estimate > 0),
        estimate.astype(np.float64) * MONTHS_IN_YEAR + lifeline,
        annual_cost,
    )
    # Avoid counting a floating-point remainder as another service month.
    remaining = max_(np.round(annual_cost - entered_total, 2), 0)
    blanks = MONTHS_IN_YEAR - entered_count
    bill = where(bill >= 0, bill, remaining / max_(blanks, 1))
    service_months = positive_count + where(remaining > 0, blanks, 0)

    if lifeline.any() and not has_input_for_period(simulation, "lifeline", period):
        # A low bill reduces only its own deduction, never the next month's.
        active = (lifeline > 0) & (
            coverage_start(spm_unit, period) <= month.start.month
        )
        deduction = where(active, spm_unit("lifeline_monthly_rate", period), 0)
    else:
        # An entered annual award has no monthly breakdown.
        monthly_limit = spm_unit("fcc_monthly_lifeline_limit", period)
        deduction = min_(monthly_limit, lifeline / max_(service_months, 1))
    return where(entered_count > 0, max_(bill - deduction, 0), without_bills)


class fcc_monthly_lifeline_limit(Variable):
    value_type = float
    dtype = np.float64
    entity = SPMUnit
    definition_period = YEAR
    quantity_type = STOCK
    unit = USD
    label = "Monthly Lifeline deduction limit for EBB and ACP"
    documentation = (
        "The federal monthly amount, with the supplement on Tribal lands, or the "
        "monthly rate implied by annual Lifeline when higher, before limiting the "
        "deduction to service months."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/FR-2012-03-02/pdf/2012-4978.pdf#page=17",
        "https://www.law.cornell.edu/cfr/text/47/54.403",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.fcc.lifeline.amount
        tribal = spm_unit.household("is_on_tribal_land", period)
        federal = p.standard + tribal * p.rural_tribal_supplement
        lifeline = full_year_lifeline(spm_unit, period)
        return max_(federal, lifeline / MONTHS_IN_YEAR)


def monthly_ebb_discount(spm_unit, period, parameters, fcc, tribal, monthly_cost):
    amount = fcc.ebb.amount
    ebb_discount = min_(monthly_cost, where(tribal, amount.tribal, amount.standard))
    if not (amount.standard or amount.tribal) or not fcc.ebb.prior_enrollment_required:
        return ebb_discount

    # The annual eligibility flag applies the enrollment rule in force at
    # the start of the period. A year starting before the cutoff needs the
    # enrollment check for its legacy months as well.
    prior_enrollment_met = parameters(
        period
    ).gov.fcc.ebb.prior_enrollment_required | spm_unit("enrolled_in_ebb", period)

    amount = fcc.acp.amount
    acp_discount = where(
        spm_unit("is_acp_eligible", period),
        min_(monthly_cost, where(tribal, amount.tribal, amount.standard)),
        0,
    )
    return where(prior_enrollment_met & (ebb_discount > acp_discount), ebb_discount, 0)


class ebb(Variable):
    value_type = float
    entity = SPMUnit
    label = "Emergency Broadband Benefit amount"
    documentation = "Emergency Broadband Benefit amount"
    definition_period = YEAR
    unit = USD
    defined_for = "is_ebb_eligible"
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2021-title47/html/USCODE-2021-title47-chap16.htm",
        "https://docs.fcc.gov/public/attachments/FCC-22-2A1.pdf#page=3",
        "https://docs.fcc.gov/public/attachments/DA-21-1654A1.pdf#page=4",
    )

    def formula(spm_unit, period, parameters):
        tribal = spm_unit.household("is_on_tribal_land", period)
        first = spm_unit("ebb_first_month", period)
        total = 0
        for number, month in enumerate(period.get_subperiods(MONTH), 1):
            monthly_cost = monthly_broadband_cost(spm_unit, period, month)
            fcc = parameters(month.stop).gov.fcc
            discount = monthly_ebb_discount(
                spm_unit, period, parameters, fcc, tribal, monthly_cost
            )
            total = total + where(first <= number, discount, 0)
        return total
