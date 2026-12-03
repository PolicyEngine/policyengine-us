from policyengine_us.model_api import *


class or_medicaid_ltss_income_trust_invalid(Variable):
    value_type = bool
    entity = Person
    label = "Oregon Medicaid LTSS income cap trust invalid"
    definition_period = MONTH
    documentation = (
        "Under OAR 461-145-0540(9)(c), an Oregon Income Cap Trust (qualifying "
        "income trust) established on or after April 1, 1995 for an OSIPM "
        "long-term care or acute-care applicant whose income exceeds 300% of "
        "the individual SSI standard must contain all of the individual's "
        "countable monthly income (funding only the overage above the cap "
        "does not comply). When any QIT deposit is reported, this variable "
        "invalidates the trust if total non-exempt deposits fall short of "
        "total countable gross income (after excluding exempt bank/security "
        "interest and dividends under OAR 461-145-0030(4) and 461-145-0108(1)(a)) "
        "at cent precision in float64."
    )
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0540",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-155-0250",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        earned_64 = np.maximum(
            np.asarray(
                person("medicaid_ltss_gross_earned_income", period), dtype=np.float64
            ),
            0.0,
        )
        unearned_64 = np.maximum(
            np.asarray(
                person("medicaid_ltss_gross_unearned_income", period), dtype=np.float64
            ),
            0.0,
        )
        investment_64 = np.maximum(
            np.asarray(
                person("medicaid_ltss_interest_income", period), dtype=np.float64
            ),
            0.0,
        ) + np.maximum(
            np.asarray(
                person("medicaid_ltss_dividend_income", period), dtype=np.float64
            ),
            0.0,
        )
        countable_inv_64 = np.maximum(
            np.asarray(
                person("or_medicaid_ltss_countable_interest_and_dividends", period),
                dtype=np.float64,
            ),
            0.0,
        )
        exempt_inv_64 = np.minimum(
            np.maximum(investment_64 - countable_inv_64, 0.0), unearned_64
        )
        countable_total_cents = np.round(
            earned_64 + np.maximum(unearned_64 - exempt_inv_64, 0.0), 2
        )

        earned_dep_64 = np.minimum(
            np.maximum(
                np.asarray(
                    person("medicaid_ltss_earned_income_deposited_to_qit", period),
                    dtype=np.float64,
                ),
                0.0,
            ),
            earned_64,
        )
        raw_unearned_dep_64 = np.maximum(
            np.asarray(
                person("medicaid_ltss_unearned_income_deposited_to_qit", period),
                dtype=np.float64,
            ),
            0.0,
        )
        exempt_dep_64 = np.maximum(
            np.asarray(
                person("medicaid_ltss_exempt_unearned_income_deposited_to_qit", period),
                dtype=np.float64,
            ),
            0.0,
        )
        non_exempt_unearned_dep_64 = np.minimum(
            np.maximum(raw_unearned_dep_64 - exempt_dep_64, 0.0),
            np.maximum(unearned_64 - exempt_inv_64, 0.0),
        )
        deposited_total_cents = np.round(earned_dep_64 + non_exempt_unearned_dep_64, 2)
        any_deposit = (earned_dep_64 > 0.0) | (raw_unearned_dep_64 > 0.0)
        return (
            (state == state.possible_values.OR)
            & any_deposit
            & (deposited_total_cents < countable_total_cents)
        )
