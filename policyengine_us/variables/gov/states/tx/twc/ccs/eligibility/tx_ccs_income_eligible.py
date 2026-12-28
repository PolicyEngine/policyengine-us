from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import smi
from policyengine_us.variables.gov.states.tx.twc.ccs.tx_ccs_family_size import (
    ccs_monthly_smi,
)


def is_within_limit(monthly_income, monthly_limit):
    # Income is a sum of 32-bit amounts, which can end a hair above the limit.
    # Compare whole cents.
    income_in_cents = np.rint(monthly_income.astype(np.float64) * 100)
    return income_in_cents <= np.rint(monthly_limit * 100)


class tx_ccs_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Texas CCS income eligible"
    definition_period = MONTH
    reference = (
        "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=24",
        "https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/15-26-twc.pdf#page=2",
        # WD Letter 20-19, attachment 1 (BCY 2020 monthly column).
        "https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/20-19-att-1-twc.pdf#page=1",
        # Printed limits by contract year, October 2020 to September 2026.
        "https://web.archive.org/web/20201020200458/https://www.twc.texas.gov/files/policy_letters/attachments/22-20-att-1-twc.pdf#page=1",
        "https://web.archive.org/web/20240908162921/https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/17-21-att-1-twc.pdf#page=1",
        "https://web.archive.org/web/20240222103310/https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/20-22-att1-twc.pdf#page=1",
        "https://web.archive.org/web/20240908021203/https://www.twc.texas.gov/sites/default/files/wf/policy-letter/wd/wd-24-23-att1-twc.pdf#page=2",
        "https://www.twc.texas.gov/sites/default/files/ccel/docs/bcy25-income-limits-twc.pdf#page=1",
        "https://www.twc.texas.gov/sites/default/files/ccel/docs/bcy-26-income-eligibility-and-maximum-psoc-twc.pdf#page=1",
    )
    defined_for = StateCode.TX

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs.income
        monthly_income = spm_unit("tx_ccs_countable_income", period)
        monthly_smi = ccs_monthly_smi(spm_unit, period, parameters)
        return is_within_limit(monthly_income, monthly_smi * p.smi_rate)

    def formula_2019_10(spm_unit, period, parameters):
        # Only the two- and seven-person rows have confirmed monthly amounts.
        p = parameters(period).gov.states.tx.twc.ccs.income
        size = spm_unit("tx_ccs_family_size", period)
        limit = ccs_monthly_smi(spm_unit, period, parameters) * p.smi_rate
        printed = (size == 2) | (size == 7)
        return is_within_limit(
            spm_unit("tx_ccs_countable_income", period),
            where(printed, np.floor(limit + 0.5), limit),
        )

    def formula_2020_10(spm_unit, period, parameters):
        # TWC prints the 85 percent limit to the nearest dollar, and the Boards
        # must use the printed table (WD Letter 24-23, p. 2).
        p = parameters(period).gov.states.tx.twc.ccs.income
        monthly_income = spm_unit("tx_ccs_countable_income", period)
        monthly_smi = ccs_monthly_smi(spm_unit, period, parameters)
        # Beyond row 15 use 40 TAC 809.41(a)(3)(A)(i) and 45 CFR 96.85(b).
        size = spm_unit("tx_ccs_family_size", period)
        limit = monthly_smi * p.smi_rate
        printed_limit = where(size <= 15, np.floor(limit + 0.5), limit)
        return is_within_limit(monthly_income, printed_limit)

    def formula_2026_10(spm_unit, period, parameters):
        p = parameters(period).gov.states.tx.twc.ccs.income
        monthly_income = spm_unit("tx_ccs_countable_income", period)
        size = max_(spm_unit("tx_ccs_family_size", period), 1)
        state = spm_unit.household("state_code_str", period)
        monthly_smi = smi(size, state, period, parameters) / MONTHS_IN_YEAR
        published_limit = p.published_monthly_income_limit.calc(size)
        income_limit = where(
            published_limit > 0, published_limit, monthly_smi * p.smi_rate
        )
        return monthly_income <= income_limit
