from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)
from policyengine_us.tools.ltss_mn_inputs import ltss_is_hospital_inpatient_at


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
        "income unchanged; Tennessee hospital inpatients and Mississippi "
        "explicitly flagged acute-care-only hospital stays likewise disallow "
        "qualified income trusts and leave gross needs-based income "
        "unchanged."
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
        state = person.household("state_code", period)
        states = state.possible_values
        batch3_state = (
            (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.TN)
            | (state == states.NM)
            | (state == states.SD)
            | (state == states.AK)
            | (state == states.MS)
            | (state == states.OK)
            | (state == states.KY)
            | (state == states.AR)
            | (state == states.IA)
            | (state == states.NV)
            | (state == states.SC)
            | (state == states.WY)
            | (state == states.VA)
            | (state == states.PA)
            | (state == states.MI)
            | (state == states.WI)
            | (state == states.RI)
        )
        branch_name = getattr(person.simulation, "branch_name", "default")

        def _month_scoped_batch3(var_name, raw_values):
            sim = getattr(person, "simulation", None)
            holder = person.get_holder(var_name) if sim is not None else None
            if sim is not None:
                v_obj = sim.tax_benefit_system.variables.get(var_name)
                if v_obj is not None and (
                    (
                        v_obj.get_formula(period) is not None
                        and not _ltss_formula_returned_none(sim, holder, period)
                    )
                    or (
                        v_obj.get_formula(period) is None
                        and (
                            getattr(v_obj, "adds", None) is not None
                            or getattr(v_obj, "subtracts", None) is not None
                        )
                    )
                ):
                    return raw_values
            input_periods = (
                holder.get_input_periods(branch_name=branch_name)
                if holder is not None
                else ()
            )
            if period in input_periods or period.this_year in input_periods:
                return raw_values
            return where(batch3_state, np.zeros_like(raw_values), raw_values)

        unearned_deposits = np.minimum(
            np.maximum(
                _recover_cents(
                    _month_scoped_batch3(
                        "medicaid_ltss_unearned_income_deposited_to_qit",
                        person(
                            "medicaid_ltss_unearned_income_deposited_to_qit", period
                        ),
                    )
                ),
                0.0,
            ),
            gross_unearned,
        )
        needs_based_deposits = np.minimum(
            np.maximum(
                _recover_cents(
                    _month_scoped_batch3(
                        "medicaid_ltss_needs_based_income_deposited_to_qit",
                        person(
                            "medicaid_ltss_needs_based_income_deposited_to_qit", period
                        ),
                    )
                ),
                0.0,
            ),
            np.minimum(gross_needs_based, unearned_deposits),
        )
        qit_adjusted_unearned = _recover_cents(
            person("medicaid_ltss_qit_adjusted_unearned_income", period)
        )
        is_temp_hosp_from_ltss_facility = person(
            "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
            period,
        ) | person(
            "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
            period,
        )
        tn_hospital_no_qit = (
            (
                (state == states.TN)
                & (
                    _month_scoped_batch3(
                        "medicaid_ltss_is_hospital_inpatient",
                        person("medicaid_ltss_is_hospital_inpatient", period),
                    )
                    > 0
                )
                & (~is_temp_hosp_from_ltss_facility)
            )
            | (
                (state == states.MS)
                & person("ms_medicaid_ltss_is_acute_care_only_hospital_stay", period)
                & person("medicaid_ltss_is_hospital_inpatient", period)
            )
            | (
                (state == states.SC)
                & person("sc_medicaid_ltss_is_acute_care_only_hospital_stay", period)
                & person("medicaid_ltss_is_hospital_inpatient", period)
            )
            | (
                (state == states.WY)
                & (
                    ltss_is_hospital_inpatient_at(person, period, parameters)
                    | person("wy_medicaid_ltss_is_state_hospital_inpatient", period)
                )
            )
        )
        wy_hospice_no_qit = (state == states.WY) & person(
            "wy_medicaid_ltss_is_hospice", period
        )
        invalid_qit = (
            person("tx_medicaid_ltss_qit_opening_month_deposit_invalid", period)
            | person("co_medicaid_ltss_income_trust_invalid", period)
            | person("or_medicaid_ltss_income_trust_invalid", period)
            | tn_hospital_no_qit
            | wy_hospice_no_qit
            | (state == states.WA)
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
        )
        return where(
            invalid_qit,
            gross_needs_based,
            np.minimum(
                np.maximum(gross_needs_based - needs_based_deposits, 0.0),
                qit_adjusted_unearned,
            ),
        )
