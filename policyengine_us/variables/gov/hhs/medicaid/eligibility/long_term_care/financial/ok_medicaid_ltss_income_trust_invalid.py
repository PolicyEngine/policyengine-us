from policyengine_us.model_api import *


class ok_medicaid_ltss_income_trust_invalid(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma Medicaid Income Pension Trust invalid"
    definition_period = MONTH
    documentation = (
        "Under Okla. Admin. Code § 317:35-5-41.6(a)(6)(B)(i) and (iii), an "
        "Oklahoma Medicaid Income Pension Trust (MIPT) requires that all "
        "monthly countable income be paid into the trust (partial deposits do "
        "not comply) and that pre-trust monthly countable income be strictly "
        "above the 300% SSI special income limit ($2,982 in 2026) and strictly "
        "less than the statewide average monthly nursing-facility cost ceiling "
        "on OKDHS Appendix C-1, Schedule VIII.B.1 ($7,535 Jan–Jun 2026; $7,637 "
        "effective July 1, 2026 under SPA OK-26-0013; see "
        "us-ok:medicaid-ltss-mipt-ceiling-strict-vs-inclusive). "
        "When any QIT deposit is reported for an Oklahoma applicant, this "
        "variable invalidates the trust if pre-trust countable income does not "
        "exceed the special income limit ($2,982), reaches or exceeds the "
        "ceiling, or if total deposits fall short of pre-trust countable "
        "income (excluding non-income VA Aid & Attendance and federal "
        "non-income payments)."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-317-35-5-41.6",
        "https://oklahoma.gov/ohca/policies-and-rules/xpolicy/medical-assistance-for-adults-and-children-eligibility/nursing-facility-services/determining-financial-eligibility-for-care-in-nursing-facility.html",
    )

    def formula_2026_01_01(person, period, parameters):
        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            unique_cent = (
                (rounded.astype(np.float32) == arr32)
                & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
                & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
            )
            return np.where(unique_cent, rounded, arr64)

        state = person.household("state_code", period)
        p_ok = parameters(
            period
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.ok
        ceiling = float(p_ok.income_trust.maximum_monthly_income)
        ssi_fbr = float(parameters(period).gov.ssa.ssi.amount.individual)
        ok_sil = round(ssi_fbr * float(p_ok.special_income_limit.rate), 2)

        earned_64 = np.maximum(
            _recover_cents(person("medicaid_ltss_gross_earned_income", period)), 0.0
        )
        unearned_64 = np.maximum(
            _recover_cents(person("medicaid_ltss_gross_unearned_income", period)), 0.0
        )
        va_aa_64 = np.minimum(
            np.maximum(
                _recover_cents(
                    person("medicaid_ltss_va_aid_and_attendance_income", period)
                ),
                0.0,
            ),
            unearned_64,
        )
        fed_excl_64 = np.minimum(
            np.maximum(
                _recover_cents(person("medicaid_ltss_excluded_non_income", period)),
                0.0,
            ),
            np.maximum(unearned_64 - va_aa_64, 0.0),
        )
        countable_pre_trust = np.maximum(
            earned_64 + unearned_64 - va_aa_64 - fed_excl_64, 0.0
        )
        earned_dep_64 = np.minimum(
            np.maximum(
                _recover_cents(
                    person("medicaid_ltss_earned_income_deposited_to_qit", period)
                ),
                0.0,
            ),
            earned_64,
        )
        raw_unearned_dep_64 = np.maximum(
            _recover_cents(
                person("medicaid_ltss_unearned_income_deposited_to_qit", period)
            ),
            0.0,
        )
        exempt_unearned_dep_64 = np.maximum(
            _recover_cents(
                person("medicaid_ltss_exempt_unearned_income_deposited_to_qit", period)
            ),
            0.0,
        )
        countable_unearned_dep_64 = np.minimum(
            np.maximum(raw_unearned_dep_64 - exempt_unearned_dep_64, 0.0),
            np.maximum(unearned_64 - va_aa_64 - fed_excl_64, 0.0),
        )
        deposited_total = earned_dep_64 + countable_unearned_dep_64
        any_deposit = (earned_dep_64 > 0.0) | (raw_unearned_dep_64 > 0.0)
        # OAC 317:35-5-41.6(a)(6)(B)(i): MIPT applies only when pre-trust
        # countable income is strictly ABOVE the categorically needy standard
        # (300% SSI FBR) and strictly LESS THAN the statewide average monthly
        # NF cost ($7,535 Jan-Jun 2026; $7,637 eff. July 1, 2026).
        not_above_sil = np.round(countable_pre_trust, 6) <= ok_sil
        at_or_above_ceiling = np.round(countable_pre_trust, 6) >= round(ceiling, 6)
        partial_deposit = np.round(deposited_total, 6) < np.round(
            countable_pre_trust, 6
        )
        return (
            (state == state.possible_values.OK)
            & any_deposit
            & (not_above_sil | at_or_above_ceiling | partial_deposit)
        )
