from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)


class medicaid_ltss_qit_adjusted_earned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS earned income after qualified income trust exclusions"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Each person's own gross earned income after qualified income "
        "trust exclusions, before other Medicaid LTSS income exclusions. "
        "Actual valid deposits are excluded in ordinary months. Texas "
        "excludes entire identified sources in the trust's opening month "
        "after a partial covered-source deposit and verification of "
        "subsequent full deposits. The deposited covered-source component "
        "is subtracted from that extension to avoid a duplicate exclusion. "
        "Under F-6820, an unverified partial opening-month deposit "
        "invalidates the trust for this screen: neither income stream "
        "receives a deposited-income exclusion. Full covered deposits "
        "retain their actual-deposit exclusion without that verification. "
        "Washington covers nursing facility services for the medically "
        "needy, so 42 USC 1396p(d)(4)(B)(iii) gives it no qualified income "
        "trust exception. WAC 182-513-1340 lists no trust deposit among "
        "its exclusions, so deposits leave Washington income unchanged. "
        "Colorado restricts Income Trust funding to monthly unearned "
        "income under C.R.S. § 15-14-412.7(3), so purported earned-income "
        "deposits leave Colorado earned income unchanged. Oregon requires "
        "an Income Cap Trust to contain all of the individual's monthly "
        "income under OAR 461-145-0540(9)(c) and ODHS IM-26-010; partial "
        "deposits invalidate both streams. Tennessee does not permit "
        "Qualified Income Trusts for standalone Institutional Medicaid Hospital "
        "(acute-care hospital inpatient) applicants under TennCare Policy "
        "115.015 (p. 3), and Mississippi (23 Miss. Admin. Code Pt. 103, "
        "R. 5.17(B) and Pt. 105, R. 6.3(A)(2)) disallows QIT/Income Trust "
        "deductions for acute-care hospital inpatients, so earned-income "
        "deposits leave standalone hospital inpatient income unchanged unless "
        "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility or "
        "medicaid_ltss_is_temporary_hospitalization_from_icf_iid is true "
        "(TennCare MCO Contract p. 91)."
    )
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/f-6800-qualified-income-trust",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=54",
        "https://www.law.cornell.edu/uscode/text/42/1396p#d_4_B",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
        "https://olls.info/crs/crs2026-title-15.htm",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.2",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0540",
        "https://www.oregon.gov/odhs/transmittals/oeptransmittals/im26010.pdf#page=2",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/InstitutionalMedicaid.pdf#page=3",
        "https://www.law.cornell.edu/regulations/mississippi/23-Miss-Code-R-103-5.17",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=20",
    )

    def formula(person, period, parameters):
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
            return where(batch3_state, 0.0, raw_values)

        raw_income_f32 = np.asarray(
            max_(person("medicaid_ltss_gross_earned_income", period), 0),
            dtype=np.float32,
        )
        raw_dep_f32 = np.asarray(
            max_(
                _month_scoped_batch3(
                    "medicaid_ltss_earned_income_deposited_to_qit",
                    person("medicaid_ltss_earned_income_deposited_to_qit", period),
                ),
                0,
            ),
            dtype=np.float32,
        )
        exempt_dep_f32 = np.asarray(
            max_(
                _month_scoped_batch3(
                    "medicaid_ltss_exempt_earned_income_deposited_to_qit",
                    person(
                        "medicaid_ltss_exempt_earned_income_deposited_to_qit", period
                    ),
                ),
                0,
            ),
            dtype=np.float32,
        )

        def _recover_unique_cent(arr32):
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            unique_cent = (
                (rounded.astype(np.float32) == arr32)
                & (np.round(rounded - 0.01, 2).astype(np.float32) != arr32)
                & (np.round(rounded + 0.01, 2).astype(np.float32) != arr32)
            )
            return np.where(unique_cent, rounded, arr64)

        income = _recover_unique_cent(raw_income_f32)
        raw_deposits = _recover_unique_cent(raw_dep_f32)
        exempt_deposits = _recover_unique_cent(exempt_dep_f32)
        deposits = np.minimum(np.maximum(raw_deposits - exempt_deposits, 0.0), income)
        covered = np.minimum(
            _recover_cents(
                max_(person("medicaid_ltss_qit_covered_earned_income", period), 0)
            ),
            income,
        )
        covered_deposits = np.minimum(
            _recover_cents(
                max_(
                    person("medicaid_ltss_qit_covered_earned_income_deposited", period),
                    0,
                )
            ),
            np.minimum(covered, deposits),
        )
        opening_month = person(
            "tx_medicaid_ltss_qit_opening_month_exclusion_applies", period
        )
        additional_exclusion = where(opening_month, covered - covered_deposits, 0.0)
        invalid_opening_deposit = person(
            "tx_medicaid_ltss_qit_opening_month_deposit_invalid", period
        )
        or_invalid_trust = person("or_medicaid_ltss_income_trust_invalid", period)
        ok_invalid_trust = person("ok_medicaid_ltss_income_trust_invalid", period)
        ia_invalid_trust = person("ia_medicaid_ltss_mait_invalid", period)
        state = person.household("state_code", period)
        states = state.possible_values
        base_net = income - deposits
        is_temp_hosp_from_ltss_facility = person(
            "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
            period,
        ) | person(
            "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
            period,
        )
        # SC MPPM 304.05.03 Ex. 1 & 304.19.01 disallow Income Trusts for acute
        # hospital inpatients. Nevada follows 42 U.S.C. § 1396p(d)(4)(B) and
        # CMS State Medicaid Manual § 3259.7(C) allowing any income (including
        # earned income) in a qualifying Miller Trust over NV MAM F-520.6(a)(2)
        # (see us-nv:medicaid-ltss-qit-earned-income-restriction).
        hospital_no_qit = (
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
        )
        return where(
            invalid_opening_deposit
            | or_invalid_trust
            | ok_invalid_trust
            | ia_invalid_trust
            | hospital_no_qit
            | (state == states.WA)
            | (state == states.CO),
            income,
            np.maximum(base_net - additional_exclusion, 0.0),
        )
