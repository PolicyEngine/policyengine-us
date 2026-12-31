from policyengine_us.model_api import *


class tx_medicaid_ltss_excluded_interest_and_dividends(Variable):
    value_type = float
    entity = Person
    label = "Texas Medicaid LTSS excluded interest and dividends"
    unit = USD
    definition_period = MONTH
    documentation = (
        "MEPD E-3331.1 excludes interest and dividends on fully countable "
        "resources from the eligibility budget regardless of amount or "
        "frequency; E-3331.2 excludes those on its specified excluded or "
        "partially excluded resources. E-3331.3 income that remains "
        "countable is reported separately and is not excluded here. "
        "This eligibility screen does not compute co-payment budgets. "
        "Other E-series exempt-income categories are outside this screen. "
        "Valid QIT deposits and covered sources must exclude these already "
        "exempt receipts to avoid counting the same exclusion twice."
    )
    reference = "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/e-3300-sources-unearned-income"

    def formula_2026_01_01(person, period, parameters):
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

        state = person.household("state_code", period)
        investment = np.maximum(
            _recover_cents(person("medicaid_ltss_interest_income", period)), 0.0
        ) + np.maximum(
            _recover_cents(person("medicaid_ltss_dividend_income", period)), 0.0
        )
        countable = np.maximum(
            _recover_cents(
                person("tx_medicaid_ltss_countable_interest_and_dividends", period)
            ),
            0.0,
        )
        remaining = np.maximum(
            _recover_cents(
                person("medicaid_ltss_qit_adjusted_unearned_income", period)
            ),
            0.0,
        )
        return where(
            state == state.possible_values.TX,
            np.minimum(np.maximum(investment - countable, 0.0), remaining),
            0.0,
        )
