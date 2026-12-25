from policyengine_us.model_api import *
from policyengine_us.tools.general import reform_changed_variable
from policyengine_us.variables.gov.states.al.dhs.tanf.income.al_tanf_countable_earned_income import (
    _compute_al_tanf_countable_earned_f64_with_bound,
    _compute_tanf_unearned_f64_with_bound,
    _lookup_exact_monthly_f64,
    _lookup_exact_monthly_f64_with_bound,
    _recover_monthly_f64,
)


class al_tanf_full_month_grant(Variable):
    value_type = float
    entity = SPMUnit
    label = "Alabama TANF full-month grant before non-financial eligibility rules"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=8",
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=26",
        "https://dhr.alabama.gov/wp-content/uploads/2022/04/Appendix-N-Sec-2-Public-Assistance-Payment-Manual.pdf#page=20",
    )
    defined_for = StateCode.AL

    def formula(spm_unit, period, parameters):
        payment_standard = spm_unit("al_tanf_payment_standard", period)
        countable_income = spm_unit("al_tanf_countable_income", period)
        sim = spm_unit.simulation

        # Recover exact float64 countable income from the sidecar (for direct
        # overrides, including partial-year allocations) or from exact float64
        # earned + unearned components so neither float32 noise nor premature
        # rounding distorts half-up whole-dollar rounding per Ala. Admin. Code
        # r. 660-2-2-.32 and DHR Manual §3115(D).
        if has_input_for_period(sim, "al_tanf_countable_income", period):
            countable_income_f64 = _lookup_exact_monthly_f64(
                spm_unit, "al_tanf_countable_income", period, countable_income
            )
        elif reform_changed_variable(
            sim.tax_benefit_system, "al_tanf_countable_income", period
        ):
            countable_income_f64 = _recover_monthly_f64(countable_income)
        else:
            earned_obs = spm_unit("al_tanf_countable_earned_income", period)
            if has_input_for_period(sim, "al_tanf_countable_earned_income", period):
                earned_f64, earned_err = _lookup_exact_monthly_f64_with_bound(
                    spm_unit,
                    "al_tanf_countable_earned_income",
                    period,
                    earned_obs,
                )
            elif reform_changed_variable(
                sim.tax_benefit_system,
                "al_tanf_countable_earned_income",
                period,
            ):
                earned_f64 = _recover_monthly_f64(earned_obs)
                earned_err = np.zeros(spm_unit.count, dtype=np.float64)
            else:
                earned_f64, earned_err = (
                    _compute_al_tanf_countable_earned_f64_with_bound(
                        spm_unit, period, parameters
                    )
                )
            unearned_f64, unearned_err = _compute_tanf_unearned_f64_with_bound(
                spm_unit, period, parameters
            )
            combined = earned_f64 + unearned_f64
            tol = (
                earned_err
                + unearned_err
                + 8.0 * np.spacing(np.abs(countable_income)).astype(np.float64)
                + 1e-3
            )
            valid = np.abs(combined - countable_income.astype(np.float64)) <= tol
            countable_income_f64 = where(
                valid, combined, _recover_monthly_f64(countable_income)
            )

        # Round at 1e-9 before half-up floor so float64 binary residue such as
        # $294.49999999999994 rounds to $295 while genuine partial-year
        # sub-half fractions (e.g. 11-month $294.499697) stay at $294.
        rounded_income = np.floor(np.round(countable_income_f64, 9) + 0.5)
        grant = min_(max_(payment_standard - rounded_income, 0), payment_standard)
        minimum_payment = parameters(period).gov.states.al.dhs.tanf.minimum_payment
        return where(grant >= minimum_payment, grant, 0)
