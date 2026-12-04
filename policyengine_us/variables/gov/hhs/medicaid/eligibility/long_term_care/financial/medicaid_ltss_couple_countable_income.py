from policyengine_us.model_api import *


class medicaid_ltss_couple_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS countable income under a couple budget"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Computes the spouses' combined income budget independently of "
        "the assistance-unit election, returning the same combined amount "
        "for each spouse. Delaware applies one $20 general exclusion to "
        "the couple's non-needs-based unearned income first, then carries "
        "the unused exclusion to combined earnings before deducting $65 "
        "and the spouses' qualifying impairment-related work expenses, "
        "then counting half the earnings remainder (DSSM 20200.2(f), "
        "20240.1 and 20240.3; 20 CFR 416.1112(c)(4)-(7)). Each person's "
        "expenses are limited to their own earnings before aggregation. "
        "Other modeled states use combined income after their qualified "
        "income trust treatment. Texas also excludes qualifying "
        "interest and dividends under MEPD E-3331.1 and E-3331.2."
    )
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/e-3300-sources-unearned-income",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=9",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=10",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=67",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=5",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
    )

    def formula_2026_01_01(person, period, parameters):
        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(np.abs(arr64 - rounded) <= half_ulp * 1.01, rounded, arr64)

        ssi_exclusions = parameters(period).gov.ssa.ssi.income.exclusions
        state = person.household("state_code", period)
        earned = person.marital_unit.sum(
            _recover_cents(person("medicaid_ltss_qit_adjusted_earned_income", period))
        )
        own_unearned = _recover_cents(
            person("medicaid_ltss_qit_adjusted_unearned_income", period)
        )
        unearned = person.marital_unit.sum(own_unearned)
        needs_based = person.marital_unit.sum(
            _recover_cents(
                person("medicaid_ltss_qit_adjusted_needs_based_income", period)
            )
        )
        unearned_disregard = np.minimum(
            np.maximum(unearned - needs_based, 0.0), float(ssi_exclusions.general)
        )
        unused_general_disregard = np.maximum(
            float(ssi_exclusions.general) - unearned_disregard, 0.0
        )
        impairment_expenses = person.marital_unit.sum(
            _recover_cents(
                person(
                    "medicaid_ltss_excluded_impairment_related_work_expenses", period
                )
            )
        )
        countable_earned = np.maximum(
            earned
            - unused_general_disregard
            - float(ssi_exclusions.earned)
            - impairment_expenses,
            0.0,
        ) * (1.0 - float(ssi_exclusions.earned_share))
        delaware_budget = unearned - unearned_disregard + countable_earned
        texas_excluded = person.marital_unit.sum(
            _recover_cents(
                person("tx_medicaid_ltss_excluded_interest_and_dividends", period)
            )
        )
        return where(
            state == state.possible_values.DE,
            delaware_budget,
            np.maximum(earned + unearned - texas_excluded, 0.0),
        )
