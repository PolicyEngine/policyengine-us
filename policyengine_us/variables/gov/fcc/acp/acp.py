from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported
from policyengine_us.variables.gov.fcc.acp.acp_first_month import acp_start
from policyengine_us.variables.gov.fcc.acp.acp_may_2024_discount import MAY_2024
from policyengine_us.variables.gov.fcc.ebb.ebb import (
    monthly_broadband_cost,
    monthly_ebb_discount,
)


def monthly_acp_discount(
    spm_unit, period, parameters, month, tribal, annual_ebb_positive, ebb_overridden
):
    monthly_cost = monthly_broadband_cost(spm_unit, period, month)
    fcc = parameters(month.stop).gov.fcc
    acp_cap = where(tribal, fcc.acp.amount.tribal, fcc.acp.amount.standard)
    acp_discount = min_(monthly_cost, acp_cap)
    if month == MAY_2024:
        passed_through = spm_unit("acp_may_2024_discount", period)
        if has_input_for_period(spm_unit.simulation, "acp_may_2024_discount", period):
            passed_through = where(
                reported(spm_unit, "acp_may_2024_discount", period),
                passed_through,
                acp_cap,
            )
        acp_discount = min_(acp_discount, max_(passed_through, 0))

    if ebb_overridden:
        # A supplied annual EBB amount has no monthly breakdown.
        amount = fcc.ebb.amount
        ebb_month = where(tribal, amount.tribal, amount.standard) > 0
    else:
        ebb_month = (
            monthly_ebb_discount(
                spm_unit, period, parameters, fcc, tribal, monthly_cost
            )
            > 0
        )
    return where(annual_ebb_positive & ebb_month, 0, acp_discount)


class acp(Variable):
    value_type = float
    entity = SPMUnit
    label = "Affordable Connectivity Program"
    documentation = "Affordable Connectivity Program amount"
    definition_period = YEAR
    unit = USD
    defined_for = "is_acp_eligible"
    reference = (
        "https://uscode.house.gov/view.xhtml?req=granuleid:USC-prelim-title47-section1752&edition=prelim",
        "https://www.govinfo.gov/content/pkg/USCODE-2021-title47/html/USCODE-2021-title47-chap16.htm",
        "https://docs.fcc.gov/public/attachments/DA-21-1654A1.pdf#page=3",
        "https://docs.fcc.gov/public/attachments/FCC-22-2A1.pdf#page=5",
        "https://docs.fcc.gov/public/attachments/DA-24-195A1.pdf#page=1",
        "https://docs.fcc.gov/public/attachments/DA-24-342A1.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        tribal = spm_unit.household("is_on_tribal_land", period)
        annual_ebb_positive = spm_unit("ebb", period) > 0
        ebb_overridden = has_input_for_period(spm_unit.simulation, "ebb", period)
        first = acp_start(spm_unit, period, parameters)
        total = 0
        for number, month in enumerate(period.get_subperiods(MONTH), 1):
            discount = monthly_acp_discount(
                spm_unit,
                period,
                parameters,
                month,
                tribal,
                annual_ebb_positive,
                ebb_overridden,
            )
            total = total + where(first <= number, discount, 0)
        return total
