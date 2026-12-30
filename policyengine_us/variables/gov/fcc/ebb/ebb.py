from policyengine_us.model_api import *


def monthly_broadband_cost(spm_unit, period, month):
    estimate = (
        max_(spm_unit("broadband_cost_after_lifeline", period), 0) / MONTHS_IN_YEAR
    )
    # Ignore carried-forward bills. Within an input array, -1 means missing.
    if not has_input_for_period(
        spm_unit.simulation, "fcc_monthly_broadband_cost", month
    ):
        return estimate
    bill = spm_unit("fcc_monthly_broadband_cost", month).astype(np.float64)
    lifeline = spm_unit("lifeline", period).astype(np.float64) / MONTHS_IN_YEAR
    return where(bill >= 0, max_(np.round(bill, 2) - lifeline, 0), estimate)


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
