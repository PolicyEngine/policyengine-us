from policyengine_us.model_api import *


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
        "deposits invalidate both streams. Tennessee (TennCare Policy "
        "115.015 p. 3) and Mississippi (23 Miss. Admin. Code Pt. 103, "
        "R. 5.17(B) and Pt. 105, R. 6.3(A)(2)) disallow QIT/Income Trust "
        "deductions for acute-care hospital inpatients, so earned-income "
        "deposits leave hospital inpatient income unchanged."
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
            return np.where(np.abs(arr64 - rounded) <= half_ulp * 1.01, rounded, arr64)

        gross_raw = max_(person("medicaid_ltss_gross_earned_income", period), 0)
        income = _recover_cents(gross_raw)
        rep_res = np.asarray(
            person(
                "medicaid_ltss_reported_gross_earned_income_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        ov_e = person("medicaid_ltss_gross_earned_income_override", period)
        ov_res = np.asarray(
            person(
                "medicaid_ltss_gross_earned_income_override_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        rep_e = person("medicaid_ltss_reported_gross_earned_income", period)
        gross_f32 = np.asarray(gross_raw, dtype=np.float32)
        sim_q = getattr(person, "simulation", None)
        bn_q = (
            getattr(sim_q, "branch_name", "default") if sim_q is not None else "default"
        )
        ge_h_q = (
            person.get_holder("medicaid_ltss_gross_earned_income")
            if sim_q is not None
            else None
        )
        gross_e_direct = ge_h_q is not None and period in ge_h_q.get_input_periods(
            branch_name=bn_q
        )
        gross_e_reformed = False
        if sim_q is not None:
            from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

            gross_e_reformed = _is_var_reformed(
                sim_q.tax_benefit_system,
                "medicaid_ltss_gross_earned_income",
                period_obj=period,
            )
        direct_res = np.asarray(
            person("medicaid_ltss_gross_earned_income_precision_residual", period),
            dtype=np.float32,
        )
        use_direct_res = (
            gross_e_direct
            & (direct_res != 0)
            & (np.abs(direct_res) <= 0.51 * np.spacing(np.abs(gross_f32)))
        )
        use_ov_res = (
            (not gross_e_direct)
            & (not gross_e_reformed)
            & (ov_res != 0)
            & (ov_e >= 0)
            & (gross_f32 == np.asarray(ov_e, dtype=np.float32))
        )
        use_rep_res = (
            (not gross_e_reformed)
            & (not gross_e_direct)
            & (ov_e < 0)
            & (rep_res != 0)
            & (gross_f32 == np.asarray(rep_e, dtype=np.float32))
        )
        income_res = np.where(
            use_direct_res,
            direct_res,
            np.where(use_ov_res, ov_res, np.where(use_rep_res, rep_res, 0.0)),
        )
        income = np.where(
            income_res != 0.0,
            np.maximum(
                gross_f32.astype(np.float64) + income_res.astype(np.float64), 0.0
            ),
            income,
        )
        raw_dep_val = max_(
            person("medicaid_ltss_earned_income_deposited_to_qit", period), 0
        )
        dep_res = np.asarray(
            person(
                "medicaid_ltss_earned_income_deposited_to_qit_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        raw_deposits = np.where(
            dep_res != 0.0,
            np.maximum(
                np.asarray(raw_dep_val, dtype=np.float32).astype(np.float64)
                + dep_res.astype(np.float64),
                0.0,
            ),
            _recover_cents(raw_dep_val),
        )
        exempt_deposits = _recover_cents(
            max_(
                person("medicaid_ltss_exempt_earned_income_deposited_to_qit", period),
                0,
            )
        )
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
        # SC MPPM 304.05.03 Ex. 1 & 304.19.01 disallow Income Trusts for acute
        # hospital inpatients; NV MAM F-520.6(a)(2) restricts Miller Trusts to
        # unearned income only.
        from policyengine_us.tools.ltss_mn_inputs import ltss_is_hospital_inpatient_at

        hospital_no_qit = (
            (
                (state == states.TN)
                | (state == states.MS)
                | (state == states.WY)
                | (
                    (state == states.SC)
                    & person(
                        "sc_medicaid_ltss_is_acute_care_only_hospital_stay", period
                    )
                )
            )
            & ltss_is_hospital_inpatient_at(person, period, parameters)
        ) | (
            (state == states.WY)
            & person("wy_medicaid_ltss_is_state_hospital_inpatient", period)
        )
        wy_hospice_no_qit = (state == states.WY) & person(
            "wy_medicaid_ltss_is_hospice", period
        )
        return where(
            invalid_opening_deposit
            | or_invalid_trust
            | ok_invalid_trust
            | ia_invalid_trust
            | hospital_no_qit
            | wy_hospice_no_qit
            | (state == states.WA)
            | (state == states.VA)
            | (state == states.PA)
            | (state == states.CO)
            | (state == states.NV),
            income,
            np.maximum(income - deposits - additional_exclusion, 0.0),
        )
