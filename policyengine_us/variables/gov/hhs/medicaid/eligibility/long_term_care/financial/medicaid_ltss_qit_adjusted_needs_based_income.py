from policyengine_us.model_api import *


class medicaid_ltss_qit_adjusted_needs_based_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS needs-based unearned income remaining outside a qualified income trust"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Computes each person's own needs-based unearned income outside "
        "the qualified income trust from gross needs-based income and "
        "its deposited source component. Deposited needs-based income "
        "cannot exceed gross needs-based income or total unearned "
        "deposits; the remaining needs-based amount cannot exceed "
        "remaining unearned income. This preserves the general exclusion "
        "carve-out when deposited source classifications are incomplete. "
        "Washington has no qualified income trust exception under "
        "42 USC 1396p(d)(4)(B)(iii), and WAC 182-513-1340 lists no trust "
        "deposit among its exclusions, so deposits leave its needs-based "
        "income unchanged."
    )
    reference = (
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=9",
        "https://www.law.cornell.edu/uscode/text/42/1396p#d_4_B",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
    )

    def formula(person, period, parameters):
        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(np.abs(arr64 - rounded) <= half_ulp * 1.01, rounded, arr64)

        gross_unearned = np.maximum(
            _recover_cents(person("medicaid_ltss_gross_unearned_income", period)), 0.0
        )
        gross_needs_based = np.minimum(
            np.maximum(
                _recover_cents(person("medicaid_ltss_needs_based_income", period)), 0.0
            ),
            gross_unearned,
        )
        unearned_deposits = np.minimum(
            np.maximum(
                _recover_cents(
                    person("medicaid_ltss_unearned_income_deposited_to_qit", period)
                ),
                0.0,
            ),
            gross_unearned,
        )
        needs_based_deposits = np.minimum(
            np.maximum(
                _recover_cents(
                    person("medicaid_ltss_needs_based_income_deposited_to_qit", period)
                ),
                0.0,
            ),
            np.minimum(gross_needs_based, unearned_deposits),
        )
        qit_adjusted_unearned = _recover_cents(
            person("medicaid_ltss_qit_adjusted_unearned_income", period)
        )
        state = person.household("state_code", period)
        states = state.possible_values
        hospital_no_qit = (
            (state == states.TN)
            | (state == states.MS)
            | (state == states.WY)
            | (
                (state == states.SC)
                & person("sc_medicaid_ltss_is_acute_care_only_hospital_stay", period)
            )
        ) & person("medicaid_ltss_is_hospital_inpatient", period)
        wy_hospice_no_qit = (state == states.WY) & person(
            "wy_medicaid_ltss_is_hospice", period
        )
        no_qit = (
            (state == states.WA)
            | (state == states.VA)
            | (state == states.PA)
            | (state == states.MI)
            | (state == states.WI)
            | (state == states.RI)
            | (state == states.LA)
            | (state == states.WV)
            | (state == states.MD)
            | (state == states.NC)
            | (state == states.KS)
            | (state == states.NE)
            | (state == states.UT)
            | (state == states.MT)
            | (state == states.ND)
            | (state == states.MA)
            | (state == states.MN)
            | (state == states.MO)
            | (state == states.CT)
            | (state == states.IL)
            | (state == states.ME)
            | (state == states.NH)
            | (state == states.VT)
            | (state == states.HI)
            | hospital_no_qit
            | wy_hospice_no_qit
        )
        return where(
            no_qit,
            gross_needs_based,
            np.minimum(
                np.maximum(gross_needs_based - needs_based_deposits, 0.0),
                qit_adjusted_unearned,
            ),
        )
