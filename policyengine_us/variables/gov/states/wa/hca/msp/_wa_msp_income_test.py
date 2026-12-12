from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


def wa_msp_income_test(person, period, parameters, tier, federal_result):
    is_wa = person.household("state_code", period) == StateCode.WA
    if not np.any(is_wa):
        return federal_result
    p = parameters(period.stop).gov.states.wa.hca.msp
    if not p.fpg_update_month:
        return federal_result

    year_lag = int(period.start.month < p.fpg_update_month)
    federal = parameters(period).gov.hhs.medicare.savings_programs.eligibility.income
    rate = federal[tier].fpl_limit
    if tier in ("qmb", "qi"):
        rate = rate + p.additional_fpl_rate[tier]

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

    def meets(income, size):
        if tier == "qmb":
            listed = np.clip(size, 1, p.max_listed_family_size)
            annual = fpg(listed, "CONTIGUOUS_US", period, parameters, year_lag)
            limit = rounded_limit(annual) + max_(size - listed, 0) * rounded_limit(
                additional
            )
            return income <= limit
        # 42 U.S.C. 1396a(a)(10)(E)(iii)-(iv) and the approved plan require
        # SLMB and QI income below the percentage of the guideline.
        annual = fpg(size, "CONTIGUOUS_US", period, parameters, year_lag)
        return income < np.round(annual * rate / MONTHS_IN_YEAR, 8)

    # The first two methods use the same income. Passing either is equivalent
    # to comparing that income to the standard for the larger family size.
    size = 1 + person("msp_tests_as_couple", period)
    if p.family_size_method:
        size = max_(size, person("wa_msp_family_size", period))
    income = person("msp_countable_income", period) - person(
        "wa_msp_long_term_care_participation", period
    )
    if year_lag:
        income = income - person("wa_msp_countable_social_security_cola", period)
    eligible = meets(income, size)
    if (
        p.lis_file_method
        and has_input_for_period(
            person.simulation, "wa_msp_lis_file_countable_income", period
        )
        and has_input_for_period(
            person.simulation, "wa_msp_lis_file_family_size", period
        )
    ):
        file_size = person("wa_msp_lis_file_family_size", period)
        file_income = person("wa_msp_lis_file_countable_income", period)
        complete = person("wa_msp_has_complete_lis_file", period)
        eligible = eligible | (
            complete & (file_size > 0) & meets(file_income, file_size)
        )
    return where(is_wa, eligible, federal_result)
