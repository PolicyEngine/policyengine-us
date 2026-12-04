from policyengine_us.model_api import *


class ia_medicaid_ltss_mait_invalid(Variable):
    value_type = bool
    entity = Person
    label = "Iowa Medical Assistance Income Trust fails strict 125% NF ceiling"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True for an Iowa institutional Medicaid LTSS applicant whose total "
        "pre-trust monthly countable income is at or above 125% of the "
        "statewide average private-pay nursing facility cost ($12,128.4625 "
        "for Jan-Jun 2026; $12,298.70 for Jul-Dec 2026) under Iowa Code "
        "§ 633C.3(1)-(2). Codified strict '<' in § 633C.3 governs over "
        "Iowa HHS webpage 'does not exceed' text (see conflict "
        "us-ia:medicaid-ltss-mait-ceiling-strict-vs-inclusive). When True, "
        "§ 633C.3(2)(b) requires all trust receipts to be paid out to the "
        "beneficiary and counted as income, disqualifying the MAIT deduction."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/633C.3.pdf",
        "https://hhs.iowa.gov/medicaid/medicaid-policies/long-term-services-and-supports-ltss",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        is_ia = state == state.possible_values.IA
        p_ia = parameters(
            period
        ).gov.hhs.medicaid.eligibility.long_term_care.financial.ia
        max_income = float(p_ia.income_trust.maximum_monthly_income)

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

        gross_e = _recover_cents(
            max_(person("medicaid_ltss_gross_earned_income", period), 0)
        )
        gross_u = _recover_cents(
            max_(person("medicaid_ltss_gross_unearned_income", period), 0)
        )
        va_aa = _recover_cents(
            max_(person("medicaid_ltss_va_aid_and_attendance_income", period), 0)
        )
        fed_non_inc = _recover_cents(
            max_(person("medicaid_ltss_excluded_non_income", period), 0)
        )
        pre_trust_countable = np.maximum(gross_e + gross_u - va_aa - fed_non_inc, 0.0)
        return is_ia & (np.round(pre_trust_countable, 6) >= np.round(max_income, 6))
