from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)


class medicaid_ltss_qit_adjusted_unearned_income(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS unearned income after qualified income trust exclusions"
    unit = USD
    definition_period = MONTH
    documentation = (
        "Each person's own gross unearned income after qualified income "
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
        "New Jersey excludes valid Qualified Income Trust deposits under "
        "its approved State Plan Amendment and Medicaid Communication "
        "No. 14-15 (which requires depositing an entire income source "
        "rather than splitting a single source). Colorado invalidates "
        "Income Trust deposits when pre-trust gross income equals or "
        "exceeds the county's regional private-pay nursing facility cost "
        "ceiling under C.R.S. § 15-14-412.7(3) and HCPF OM 25-073. "
        "Ohio (Ohio Admin. Code 5160:1-6-03.2) and Alabama (42 USC "
        "1396p(d)(4)(B); Alabama Medicaid Form 262) exclude valid QIT "
        "deposits; Alabama Form 262 requires depositing the entire selected "
        "income check(s) rather than splitting a single check, which is "
        "assumed when aggregate monthly deposits are supplied. Oregon "
        "requires an Income Cap Trust to contain all of the individual's "
        "monthly income under OAR 461-145-0540(9)(c) and ODHS IM-26-010; "
        "partial deposits invalidate the trust. Georgia (GA DHS Medicaid "
        "Policy Manual § 2407, which requires full-dollar overage funding "
        "not deposited directly from the income source and sets distinct "
        "application and ongoing funding deadlines), Indiana (405 IAC "
        "2-3-29 and 2-1.1-5(g)(4), whose cross-reference to 2-3-22(i)(2) "
        "was renumbered to 2-3-22(i)(3) and superseded by 2-3-29), Idaho (IDAPA "
        "16.03.05.872.02, requiring direct same-calendar-month funding and "
        "permitting partial deposits), Arizona (A.R.S. § 36-2934.01; "
        "callers must only report deposits for a trust satisfying "
        "§ 36-2934.01(E)'s private-pay-rate ceiling and must report "
        "countable beneficiary/food/shelter disbursements in "
        "az_medicaid_ltss_income_only_trust_countable_distributions under "
        "§ 36-2934.01(D)), Tennessee (Tenn. Comp. R. & Regs. "
        "1200-13-20-.06(3)(h)4; disallowed for standalone Institutional "
        "Medicaid Hospital when medicaid_ltss_is_hospital_inpatient is true "
        "and neither medicaid_ltss_is_temporary_hospitalization_from_nursing_facility "
        "nor medicaid_ltss_is_temporary_hospitalization_from_icf_iid is true "
        "per TennCare Institutional Medicaid Policy 115.015 p. 3 and MCO "
        "Contract p. 91), New Mexico "
        "(N.M. Admin. Code § 8.281.510.11(C); callers must include any "
        "countable trust food/shelter disbursements paid to or for the "
        "beneficiary outside trust deposits), South Dakota (S.D. Admin. "
        "R. 67:46:05:33.01, Medicaid income trust; callers report gross "
        "monthly deposits in medicaid_ltss_unearned_income_deposited_to_qit "
        "and separately report countable monthly distributions returned to "
        "the beneficiary in medicaid_ltss_qit_countable_distributions), "
        "Alaska (7 AAC 100.606 and 100.610, qualifying income trust; "
        "callers report gross monthly deposits in "
        "medicaid_ltss_unearned_income_deposited_to_qit and separately "
        "report countable direct beneficiary distributions and countable "
        "third-party vendor payments in "
        "medicaid_ltss_qit_countable_distributions), and Mississippi "
        "(23 Miss. Admin. Code Pt. 103, R. 5.17 and Pt. 105, R. "
        "6.3(A)(2): disallowed for acute-care-only long-term hospitalization "
        "when both medicaid_ltss_is_hospital_inpatient and "
        "ms_medicaid_ltss_is_acute_care_only_hospital_stay are true, while "
        "hospital swing-bed LTSS stays under MS DOM Eligibility Manual "
        "Ch. 500 § 500.12 (Revised July 2025, p. 101) remain eligible for "
        "Income Trusts, and callers "
        "must only report deposits when pre-trust income is below the "
        "facility's private-pay rate) exclude valid QIT/Miller Trust "
        "deposits."
    )
    reference = (
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/f-6800-qualified-income-trust",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=54",
        "https://www.law.cornell.edu/uscode/text/42/1396p#d_4_B",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
        "https://www.nj.gov/humanservices/dmahs/documents/providers-stakeholders/resources/medicaid/2014/14-15_Qualified_Income_Trust.pdf#page=1",
        "https://olls.info/crs/crs2026-title-15.htm",
        "https://hcpf.colorado.gov/sites/hcpf/files/HCPF%20OM%2025-073%202026%20Social%20Security%20Cost%20of%20Living%20Adjustments.pdf#page=3",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.2",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0540",
        "https://www.oregon.gov/odhs/transmittals/oeptransmittals/im26010.pdf#page=2",
        "https://www.medicaid.alabama.gov/documents/9.0_Resources/9.4_Forms_Library/9.4.1_Applicant-Recipient_Forms/9.4.1_Form_262_QIT_Packet.pdf#page=2",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2407/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1.1-5",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-29",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=71",
        "https://www.azleg.gov/ars/36/02934-01.htm",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.06",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/InstitutionalMedicaid.pdf#page=3",
        "https://www.srca.nm.gov/parts/title08/08.281.0510.html",
        "https://www.law.cornell.edu/regulations/south-dakota/ARSD-67-46-05-33.01",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.610",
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
            return where(batch3_state, 0.0, raw_values)

        raw_income_f32 = np.asarray(
            max_(person("medicaid_ltss_gross_unearned_income", period), 0),
            dtype=np.float32,
        )
        raw_dep_f32 = np.asarray(
            max_(
                _month_scoped_batch3(
                    "medicaid_ltss_unearned_income_deposited_to_qit",
                    person("medicaid_ltss_unearned_income_deposited_to_qit", period),
                ),
                0,
            ),
            dtype=np.float32,
        )
        exempt_dep_f32 = np.asarray(
            max_(
                _month_scoped_batch3(
                    "medicaid_ltss_exempt_unearned_income_deposited_to_qit",
                    person(
                        "medicaid_ltss_exempt_unearned_income_deposited_to_qit", period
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
        rep_res = np.asarray(
            person(
                "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        ov_u = person("medicaid_ltss_gross_unearned_income_override", period)
        ov_res = np.asarray(
            person(
                "medicaid_ltss_gross_unearned_income_override_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        rep_u = person("medicaid_ltss_reported_gross_unearned_income", period)
        sim_q = getattr(person, "simulation", None)
        bn_q = (
            getattr(sim_q, "branch_name", "default") if sim_q is not None else "default"
        )
        gu_h_q = (
            person.get_holder("medicaid_ltss_gross_unearned_income")
            if sim_q is not None
            else None
        )
        gross_u_direct = gu_h_q is not None and period in gu_h_q.get_input_periods(
            branch_name=bn_q
        )
        gross_u_reformed = False
        if sim_q is not None:
            from policyengine_us.tools.ltss_mn_inputs import _is_var_reformed

            gross_u_reformed = _is_var_reformed(
                sim_q.tax_benefit_system,
                "medicaid_ltss_gross_unearned_income",
                period_obj=period,
            )
        direct_res = np.asarray(
            person("medicaid_ltss_gross_unearned_income_precision_residual", period),
            dtype=np.float32,
        )
        use_direct_res = (
            gross_u_direct
            & (direct_res != 0)
            & (np.abs(direct_res) <= 0.51 * np.spacing(np.abs(raw_income_f32)))
        )
        use_ov_res = (
            (not gross_u_direct)
            & (not gross_u_reformed)
            & (ov_res != 0)
            & (ov_u >= 0)
            & (raw_income_f32 == np.asarray(ov_u, dtype=np.float32))
        )
        use_rep_res = (
            (not gross_u_reformed)
            & (not gross_u_direct)
            & (ov_u < 0)
            & (rep_res != 0)
            & (raw_income_f32 == np.asarray(rep_u, dtype=np.float32))
        )
        income_res = np.where(
            use_direct_res,
            direct_res,
            np.where(use_ov_res, ov_res, np.where(use_rep_res, rep_res, 0.0)),
        )
        income = np.where(
            income_res != 0.0,
            np.maximum(
                raw_income_f32.astype(np.float64) + income_res.astype(np.float64), 0.0
            ),
            income,
        )
        dep_res = np.asarray(
            person(
                "medicaid_ltss_unearned_income_deposited_to_qit_precision_residual",
                period,
            ),
            dtype=np.float32,
        )
        raw_deposits = np.where(
            dep_res != 0.0,
            np.maximum(
                raw_dep_f32.astype(np.float64) + dep_res.astype(np.float64),
                0.0,
            ),
            _recover_unique_cent(raw_dep_f32),
        )
        exempt_deposits = _recover_unique_cent(exempt_dep_f32)
        deposits = np.minimum(np.maximum(raw_deposits - exempt_deposits, 0.0), income)
        covered = np.minimum(
            _recover_cents(
                max_(person("medicaid_ltss_qit_covered_unearned_income", period), 0)
            ),
            income,
        )
        covered_deposits = np.minimum(
            _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_qit_covered_unearned_income_deposited",
                        period,
                    ),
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
        co_invalid_trust = person("co_medicaid_ltss_income_trust_invalid", period)
        or_invalid_trust = person("or_medicaid_ltss_income_trust_invalid", period)
        ok_invalid_trust = person("ok_medicaid_ltss_income_trust_invalid", period)
        ia_invalid_trust = person("ia_medicaid_ltss_mait_invalid", period)
        state = person.household("state_code", period)
        base_net = income - deposits
        is_temp_hosp_from_ltss_facility = person(
            "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
            period,
        ) | person(
            "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
            period,
        )
        from policyengine_us.tools.ltss_mn_inputs import ltss_is_hospital_inpatient_at

        hospital_no_qit = (
            (
                (state == state.possible_values.TN)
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
                (state == state.possible_values.MS)
                & person("ms_medicaid_ltss_is_acute_care_only_hospital_stay", period)
                & person("medicaid_ltss_is_hospital_inpatient", period)
            )
            | (
                (state == state.possible_values.SC)
                & person("sc_medicaid_ltss_is_acute_care_only_hospital_stay", period)
                & person("medicaid_ltss_is_hospital_inpatient", period)
            )
            | (
                (state == state.possible_values.WY)
                & (
                    ltss_is_hospital_inpatient_at(person, period, parameters)
                    | person("wy_medicaid_ltss_is_state_hospital_inpatient", period)
                )
            )
        )
        wy_hospice_no_qit = (state == state.possible_values.WY) & person(
            "wy_medicaid_ltss_is_hospice", period
        )
        # Nevada follows 42 U.S.C. § 1396p(d)(4)(B) and CMS State Medicaid
        # Manual § 3259.7(C) allowing both earned and unearned income in a
        # qualifying Miller Trust over NV MAM F-520.6(a)(2)
        # (see us-nv:medicaid-ltss-qit-earned-income-restriction).
        return where(
            invalid_opening_deposit
            | co_invalid_trust
            | or_invalid_trust
            | ok_invalid_trust
            | ia_invalid_trust
            | hospital_no_qit
            | wy_hospice_no_qit
            | (state == state.possible_values.WA)
            | (state == state.possible_values.VA)
            | (state == state.possible_values.PA)
            | (state == state.possible_values.MI)
            | (state == state.possible_values.WI)
            | (state == state.possible_values.RI)
            | (state == state.possible_values.LA)
            | (state == state.possible_values.WV)
            | (state == state.possible_values.MD)
            | (state == state.possible_values.NC)
            | (state == state.possible_values.KS)
            | (state == state.possible_values.NE)
            | (state == state.possible_values.UT)
            | (state == state.possible_values.MT)
            | (state == state.possible_values.ND)
            | (state == state.possible_values.MA)
            | (state == state.possible_values.MN)
            | (state == state.possible_values.MO)
            | (state == state.possible_values.CT)
            | (state == state.possible_values.IL)
            | (state == state.possible_values.ME)
            | (state == state.possible_values.NH)
            | (state == state.possible_values.VT)
            | (state == state.possible_values.HI),
            income,
            np.maximum(base_net - additional_exclusion, 0.0),
        )
