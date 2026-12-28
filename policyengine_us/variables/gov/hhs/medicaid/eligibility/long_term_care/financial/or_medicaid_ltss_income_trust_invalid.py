from policyengine_us.model_api import *


class or_medicaid_ltss_income_trust_invalid(Variable):
    value_type = bool
    entity = Person
    label = "Oregon Medicaid LTSS income cap trust invalid"
    definition_period = MONTH
    documentation = (
        "Under OAR 461-145-0540(9)(c) and ODHS transmittal IM-26-010, an "
        "Oregon Income Cap Trust (qualifying income trust) established on or "
        "after April 1, 1995 for an OSIPM long-term care or acute-care "
        "applicant whose countable income exceeds 300% of the individual SSI "
        "standard must contain all of the individual's monthly income "
        "(funding only the overage above the cap, or withholding excluded "
        "bank interest outside a required trust, does not comply). When any "
        "QIT deposit is reported, this variable invalidates the trust if "
        "total raw monthly deposits fall short of total gross monthly income "
        "at cent precision in float64. ODHS's approved funding-verification "
        "grace period of up to 90 days in specified circumstances (IM-26-010, "
        "p. 2) is unmodeled."
    )
    reference = (
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0540",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-155-0250",
        "https://www.oregon.gov/odhs/transmittals/oeptransmittals/im26010.pdf#page=2",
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
        gross_total_cents = np.round(earned_64 + unearned_64, 2)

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
        deposited_total_cents = np.round(
            earned_dep_64 + np.minimum(raw_unearned_dep_64, unearned_64), 2
        )
        any_deposit = (earned_dep_64 > 0.0) | (raw_unearned_dep_64 > 0.0)
        return (
            (state == state.possible_values.OR)
            & any_deposit
            & (deposited_total_cents < gross_total_cents)
        )
