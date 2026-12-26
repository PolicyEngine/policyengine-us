from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.vt.dcf.ccfap._income_schedule import (
    countable_income_cents,
    exact_level_cents,
    printed_level_cents,
    schedule_guidelines,
    schedule_rows,
)


class vt_ccfap_family_share(Variable):
    value_type = float
    entity = SPMUnit
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.VT
    label = "Vermont CCFAP monthly family share (copayment)"
    reference = (
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/Benefits/CCFAP-Income-Guidelines.pdf",
        "https://outside.vermont.gov/dept/DCF/Shared%20Documents/CDD/CCFAP/CCFAP-Regulations.pdf#page=17",
        # Section (a)(2)
        "https://legislature.vermont.gov/statutes/section/33/035/03512",
        # Schedule effective March 22, 2026
        "https://dcf.vermont.gov/benefits/ccfap/income-guidelines",
        # Rates before and after July 2, 2023
        "https://legislature.vermont.gov/assets/Legislative-Reports/Act-76-CCFAP-Rates-Jan-2024.pdf#page=6",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.vt.dcf.ccfap
        income = spm_unit("vt_ccfap_countable_income", period)
        fpg = spm_unit("spm_unit_fpg", period)
        fpl_ratio = where(fpg > 0, income / fpg, 0)

        exempt = spm_unit("vt_ccfap_categorically_exempt", period)

        weekly_share = p.family_share.scale.calc(fpl_ratio)
        monthly_share = weekly_share * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        return where(exempt, 0, monthly_share)

    def formula_2022_08_01(spm_unit, period, parameters):
        # The first schedule with weekly shares took effect on July 31, 2022.
        # Until July 2, 2023 the state paid less to a program with fewer than
        # five STARS. The model carries the five-STARS rates back and has no
        # input for the rating, so it reads the schedule only where the
        # schedule raises the share.
        own_size = vt_ccfap_family_share.formula(spm_unit, period, parameters)
        schedule = vt_ccfap_family_share.formula_2023_07_01(
            spm_unit, period, parameters
        )
        return max_(own_size, schedule)

    def formula_2023_07_01(spm_unit, period, parameters):
        income = countable_income_cents(spm_unit, period, parameters)
        column, own_size = schedule_guidelines(spm_unit, period, parameters)
        weekly_share = own_size_share = 0
        for rate, amount in schedule_rows(period, parameters):
            above_row = income > printed_level_cents(column, rate)
            weekly_share = where(above_row, amount, weekly_share)
            above_exact_level = income > exact_level_cents(own_size, rate)
            own_size_share = where(above_exact_level, amount, own_size_share)
        # 33 V.S.A. 3512(a)(2) bars a co-payment up to a share of the guideline
        # for the family's own size (175 percent since April 2024), whichever row
        # of the column the income is in.
        exempt = spm_unit("vt_ccfap_categorically_exempt", period)
        monthly_share = weekly_share * WEEKS_IN_YEAR / MONTHS_IN_YEAR
        return where(exempt | (own_size_share == 0), 0, monthly_share)
