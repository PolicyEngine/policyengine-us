from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicare.savings_programs.income._msp_guidelines import (
    msp_annual_amount,
)
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def wa_msp_income_test(person, period, parameters, tier, federal_result):
    p = parameters(period.stop).gov.states.wa.hca.msp
    if not p.fpg_update_month:
        return federal_result

    # Every method counts income the same way (WAC 182-517-0100(3)(b)), so
    # passing any of them is passing the standard for the largest family size.
    # Not modeled: a long-term care client's participation. A caller who knows
    # it can enter msp_countable_income.
    size = 1 + person("msp_tests_as_couple", period)
    if p.family_size_method:
        size = max_(size, person("wa_msp_family_size", period))
    if p.lis_file_method:
        # The Extra Help application also counts other relatives the couple
        # supports. Everyone is taken to have applied for Extra Help.
        size = max_(size, person("part_d_lis_family_size", period.this_year))

    income = person("msp_countable_income", period)
    year_lag = int(period.start.month < p.fpg_update_month)
    federal = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
    rate = max(federal[tier].fpl_limit, federal.state_fpl_limit[tier].WA)
    if tier != "qmb":
        # 42 U.S.C. 1396a(a)(10)(E)(iii)-(iv) and the approved plan require
        # SLMB and QI income below the percentage of the guideline.
        annual = fpg(size, "CONTIGUOUS_US", period, parameters, year_lag)
        return msp_annual_amount(income) < np.round(annual * rate, 2)

    def rounded_limit(annual_fpl):
        monthly = annual_fpl / MONTHS_IN_YEAR
        if p.monthly_fpl_rounding[0] == "up":
            monthly = np.ceil(monthly)
        elif p.monthly_fpl_rounding[0] == "nearest":
            monthly = np.floor(monthly + 0.5)
        return np.floor(np.round(monthly * rate, 8) + 0.5)

    additional = parameters(
        period.last_year if year_lag else period
    ).gov.hhs.fpg.additional_person.CONTIGUOUS_US
    listed = np.clip(size, 1, p.max_listed_family_size)
    annual = fpg(listed, "CONTIGUOUS_US", period, parameters, year_lag)
    limit = rounded_limit(annual) + max_(size - listed, 0) * rounded_limit(additional)
    return income <= limit
