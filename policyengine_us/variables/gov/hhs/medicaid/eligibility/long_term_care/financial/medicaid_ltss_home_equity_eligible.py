from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)
from policyengine_us.tools.ltss_mn_inputs import ltss_is_hospital_inpatient_at


class medicaid_ltss_home_equity_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets Medicaid LTSS home-equity threshold"
    definition_period = MONTH
    documentation = (
        "Applies the 42 USC 1396p(f) substantial home equity payment bar "
        "from explicit home value, encumbrance, fractional-ownership, "
        "resident-exception, and hardship inputs. Washington (WAC "
        "182-513-1350(8)(c)), New Jersey (DMAHS Medicaid Communication "
        "No. 26-05, page 2), and Colorado (HCPF Operational Memo OM "
        "25-073, page 5) elect the federal maximum limit; Texas (TX "
        "Appendix XXXI), Delaware (DSSM 20320.7.B and 20320.7.E), "
        "Florida (Fla. Admin. Code Ann. R. 65A-1.712(5)(a); DCF ESS "
        "Policy Manual 1640.0307.04 and Appendix A-9), Ohio (Ohio Admin. "
        "Code 5160:1-6-02.1; O.R.C. § 5163.32), Oregon (OAR "
        "461-145-0220(2)(a)(B)(iii)), Alabama (Ala. Admin. Code r. "
        "560-X-25-.06(2)(e)1), Georgia (GA DHS Medicaid Policy Manual "
        "§ 2316 Step 5 and Appendix A1 Chart A1.15), Indiana (405 IAC "
        "2-3-14(d) and approved SPA IN-10-014; following federal 42 USC "
        "1396p(f) and CMS Partnership guidance SMDL LTCEnclosure p. 4, "
        "under which a Long-Term Care Partnership resource disregard does "
        "not waive the separate section 1396p(f) home-equity payment bar, "
        "and following 42 USC 1396p(f)(2)(B) for any resident child under "
        "21), and Idaho (42 USC 1396p(f) CPI-indexed federal minimum "
        "floor; IDAPA 16.03.05.238.02 prints $750,000 and Idaho's current "
        "State Plan election between the $752,000 floor and the $1,130,000 "
        "indexed maximum from its 2006 rulemaking is unverified online, so "
        "equity above the federal minimum fails closed), Arizona (42 USC "
        "1396p(f); AHCCCS EPM Chapter 700 Home Property — $752,000 in "
        "2026), Tennessee (Tenn. Comp. R. & Regs. "
        "1200-13-20-.06(3)(c); acute-care Institutional Medicaid Hospital "
        "inpatients under TennCare Policy 115.015 receive no LTSS and are "
        "exempt from the 42 USC 1396p(f)(1)(A) home-equity bar), New "
        "Mexico (N.M. Admin. Code §§ 8.281.500.13(E)-(F) and "
        "8.200.510.15), South Dakota (S.D. Admin. R. 67:46:05:15, "
        "$752,000 effective July 1, 2026 under 52 SDR 125 and 42 USC "
        "1396p(f) CPI-indexed federal floor from January 1, 2026; "
        "pre-January 1, 2006 continuous-eligibility grandfathering is "
        "supported via medicaid_ltss_grandfathered_pre_2006_home_equity), Alaska (42 USC "
        "1396p(f) CPI-indexed $752,000 federal floor governing over "
        "unindexed $500,000 text in 7 AAC 100.502(a)(3)), and "
        "Mississippi (23 Miss. Admin. Code Pt. 103, R. 4.22, inapplicable "
        "to acute-care-only long-term hospitalization under Pt. 105, R. "
        "6.3(A)(2) and 42 USC 1396p(f) when both "
        "medicaid_ltss_is_hospital_inpatient and "
        "ms_medicaid_ltss_is_acute_care_only_hospital_stay are true; "
        "hospital swing-bed LTSS stays under MS DOM Eligibility Manual "
        "Ch. 500 § 500.12 (Revised July 2025, p. 101) remain subject to the "
        "$752,000 home-equity bar), Oklahoma (OKDHS Appendix C-1, Schedule "
        "VIII.D.2), Kentucky "
        "(907 KAR 20:025 § 1(4), inapplicable to acute-care hospital "
        "inpatients under 42 USC 1396p(f)(1)(A)), and Arkansas (AR DHS MS "
        "E-517) apply the "
        "CPI-indexed federal minimum, which from 2028 cannot exceed the "
        "$1,000,000 non-agricultural maximum set by P.L. 119-21 section "
        "71108. Federal DRA 2005 section 6014(b) pre-January 1, 2006 "
        "application-filing continuous-eligibility grandfathering is modeled "
        "nationally via medicaid_ltss_grandfathered_pre_2006_home_equity "
        "(including for Ohio under 5160:1-6-02.1(F), Oregon under OAR "
        "461-145-0220(2)(a), and Oklahoma/Kentucky/Arkansas; governing over "
        "state agency post-January 1, 2006 administrative cutoffs such as "
        "AHCCCS MA705K.2's July 1, 2006 approval cutoff and Florida DCF "
        "Manual § 1640.0307.04's November 1, 2007 state date; see "
        "us-az:medicaid-ltss-home-equity-grandfathering-cutoff and "
        "us-fl:medicaid-ltss-home-equity-grandfathering-cutoff). "
        "Oregon also exempts homes occupied by a dependent relative under "
        "OAR 461-145-0220(2)(a)(B)(i) "
        "(or_medicaid_ltss_home_occupied_by_dependent_relative) only for "
        "acute-care-only coverage determinations "
        "(or_medicaid_ltss_is_acute_care_only_determination); under 42 USC "
        "1396p(f), CMS SMD-14-001, and Oregon SPA OR-23-0040, that state "
        "exception cannot bypass the federal LTSS home-equity payment bar "
        "for nursing-facility or hospital swing-bed LTSS requests. "
        "Elections in other states are unmodeled: equity at or below the "
        "federal minimum passes, because no state may bar payment below "
        "that amount, and higher equity fails closed. This screen is not "
        "gated on the financial pathway because the payment bar applies to "
        "every long-term care applicant; the composite screen applies the "
        "pathway gate. Delaware treats spouses as one owner (DSSM "
        "20320.7.C), so their individual shares in the marital unit are "
        "combined even when their income/resources are budgeted separately. "
        "For high-value homes above float32 cent precision ($131,072), callers "
        "may supply exact integer cents via medicaid_ltss_home_market_value_cents "
        "and medicaid_ltss_home_encumbrances_cents alongside rational ownership "
        "shares (medicaid_ltss_home_ownership_share_numerator / _denominator). "
        "A person with no applicable equity interest passes, and a resident "
        "spouse or child exception or a granted hardship waiver passes "
        "regardless of the equity amount or ownership share. The "
        "agricultural-land limit in the separate annual "
        "is_medicaid_long_term_care_home_equity_eligible chassis is not "
        "modeled here; that chassis applies the federal maximum in every "
        "state, so it passes Texas, Delaware, or Florida equity between "
        "the federal minimum and maximum that this screen bars (follow-up: "
        "PolicyEngine/policyengine-us#9895). Because PolicyEngine Core "
        "stores currency inputs in float32 (ULP $0.0625 at $752,000), "
        "cent recovery applies only below $131,072 where cents are "
        "injective in float32; home values above $131,072 should be "
        "supplied in whole dollars or float32-exact amounts. Callers "
        "needing exact fractional or high-precision decimal ownership "
        "shares may supply reduced int32 integers in "
        "medicaid_ltss_home_ownership_share_numerator and "
        "medicaid_ltss_home_ownership_share_denominator "
        "(0 <= numerator <= denominator <= 2,147,483,647), which are "
        "evaluated with exact rational arithmetic and no threshold "
        "rounding."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396p#f",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/cib12092025.pdf#page=3",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=17",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1350",
        "https://www.hca.wa.gov/assets/free-or-low-cost/income-standards-20260101.pdf#page=3",
        "https://www.nj.gov/humanservices/dmahs/documents/providers-stakeholders/resources/medicaid/2026/26-05_Community_Spousal_Maintenance_Updates.pdf#page=2",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-712",
        "https://ffic.myflfamilies.com/manual/1630.pdf#page=12",
        "https://ffic.myflfamilies.com/manual/essfiles/30451.pdf",
        "https://hcpf.colorado.gov/sites/hcpf/files/HCPF%20OM%2025-073%202026%20Social%20Security%20Cost%20of%20Living%20Adjustments.pdf#page=5",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-02.1",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-145-0220",
        "https://www.medicaid.gov/medicaid/spa/downloads/OR-23-0040.pdf#page=4",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.06",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2316/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a1/2026-abd-limits/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-14",
        "https://www.medicaid.gov/State-resource-center/Medicaid-State-Plan-Amendments/Downloads/IN/IN-10-014-Att.pdf#page=8",
        "https://downloads.cms.gov/cmsgov/archived-downloads/SMDL/downloads/LTCEnclosure.pdf#page=4",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=21",
        "https://epm.azahcccs.gov/EligibilityPolicyManual/Policy/Chapter_700_Resources/705_Resource_Types/K_Home_Property.htm",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.06",
        "https://www.tn.gov/content/dam/tn/tenncare/documents/InstitutionalMedicaid.pdf#page=3",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://www.srca.nm.gov/nmac-home/new-mexico-register/volume-xxxvii-issue-16/adopted-rules-issue-16/",
        "https://sdlegislature.gov/Rules/Administrative/67:46:05:15",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.502",
        "https://www.law.cornell.edu/regulations/mississippi/23-Miss-Code-R-103-4.22",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=20",
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/searchcenter/okdhsformresults/c-1.pdf#page=4",
        "https://apps.legislature.ky.gov/law/kar/titles/907/020/025/",
        "https://codeofarrules.arkansas.gov/Rules/PartDocument?partID=1333#page=188",
        "https://humanservices.arkansas.gov/rules/medical-services-policy-manual/",
        "https://policies.ncdhhs.gov/wp-content/uploads/ma-2242-Home-Equity-Value-For-Evaluating-Instititional-Services.pdf",
        "https://www.law.cornell.edu/regulations/kansas/K-A-R-129-6-108",
        "https://www.law.cornell.edu/regulations/nebraska/477-Neb-Admin-Code-ch-24-SS-001",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care
        state = person.household("state_code", period)
        states = state.possible_values
        # The home-equity limits are annual (YEAR) parameters compared with a
        # stock of equity in a MONTH formula, so they are read as-is without
        # dividing by twelve.
        # From 2028, P.L. 119-21 section 71108 deems an indexed
        # non-agricultural amount above $1,000,000 equal to $1,000,000, so
        # the uprated federal minimum cannot exceed the federal maximum.
        nm_grandfathered = (
            (state == states.NM)
            & ~person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person(
                "nm_medicaid_ltss_grandfathered_pre_march_2018_home_equity", period
            )
        )
        # Minn. Stat. § 256B.056 subd. 2a(a) & 42 U.S.C. § 1396p(f)(1)(C): $752,000 federal-minimum home-equity cap in 2026
        elects_federal_maximum = (
            (state == states.WA)
            | (state == states.NJ)
            | (state == states.CO)
            | (state == states.MA)
            | (state == states.CT)
            | (state == states.ME)
            | (state == states.HI)
            | (state == states.CA)
            | (state == states.NY)
            | (state == states.DC)
        )
        federal_floor_limit = min_(p.home_equity.minimum_limit, p.home_equity.limit)
        # 42 U.S.C. § 1396p(f)(1)(B)-(C) & P.L. 119-21: New Mexico's fixed
        # $858,000 grandfathered pre-March 2018 limit (SPA NM-18-0001) cannot
        # drop below the CPI-indexed federal statutory floor in future years.
        nm_grandfathered_limit = max_(
            p.financial.nm.home_equity.grandfathered_pre_march_2018_limit,
            federal_floor_limit,
        )
        # CMS-approved SPA WY-26-0004 (approved June 12, 2026) increases
        # Wyoming's home equity limit from the federal CPI-indexed floor
        # ($752,000 Jan-Jun 2026) to $1,000,000 effective July 1, 2026.
        wy_limit = min_(p.financial.wy.home_equity.limit, p.home_equity.limit)
        wy_limit64 = min(
            float(p.financial.wy.home_equity.limit), float(p.home_equity.limit)
        )
        base_home_equity_limit = where(
            state == states.WY,
            wy_limit,
            where(
                elects_federal_maximum,
                p.home_equity.limit,
                federal_floor_limit,
            ),
        )
        home_equity_limit = where(
            nm_grandfathered,
            nm_grandfathered_limit,
            base_home_equity_limit,
        )
        federal_floor_limit64 = np.minimum(
            float(p.home_equity.minimum_limit), float(p.home_equity.limit)
        )
        home_equity_limit64 = np.where(
            nm_grandfathered,
            np.maximum(
                float(p.financial.nm.home_equity.grandfathered_pre_march_2018_limit),
                federal_floor_limit64,
            ),
            np.where(
                state == states.WY,
                wy_limit64,
                np.where(
                    elects_federal_maximum,
                    float(p.home_equity.limit),
                    federal_floor_limit64,
                ),
            ),
        )
        home_market_value = person("medicaid_ltss_home_market_value", period)
        home_value_cents = person("medicaid_ltss_home_market_value_cents", period)
        va_tax_assessed = person("va_medicaid_ltss_home_tax_assessed_value", period)
        va_tax_res = person(
            "va_medicaid_ltss_home_tax_assessed_value_precision_residual", period
        )
        use_va_tax = (state == states.VA) & (va_tax_assessed >= 0)
        # Cal. Welf. & Inst. Code § 14006.15(a) (AB 116 § 65): California uses
        # the lesser of the latest county tax-assessed value and a qualified
        # market appraisal (including explicit $0 appraisals and exact-cent
        # overrides/residuals), net of encumbrances.
        ca_assessed = person("ca_medicaid_ltss_home_assessed_value", period)
        ca_assessed_res = person(
            "ca_medicaid_ltss_home_assessed_value_precision_residual", period
        )
        ca_assessed_exact64 = np.asarray(ca_assessed, dtype=np.float32).astype(
            np.float64
        ) + np.asarray(ca_assessed_res, dtype=np.float32).astype(np.float64)
        ca_appraisal_val64 = where(
            home_value_cents >= 0,
            home_value_cents.astype(np.float64) / 100.0,
            np.asarray(home_market_value, dtype=np.float64),
        )
        hv_explicit_mk = np.asarray(
            person("medicaid_ltss_home_market_value_explicit_marker", period),
            dtype=bool,
        )
        hv_sim_ca = getattr(person, "simulation", None)
        if hv_sim_ca is not None and not np.any(hv_explicit_mk):
            hv_bn_ca = getattr(hv_sim_ca, "branch_name", "default")
            hv_h_ca = person.get_holder("medicaid_ltss_home_market_value")
            hv_mk_h_ca = person.get_holder(
                "medicaid_ltss_home_market_value_explicit_marker"
            )
            if (
                hv_h_ca is not None
                and period in hv_h_ca.get_input_periods(branch_name=hv_bn_ca)
                and (
                    hv_mk_h_ca is None
                    or period not in hv_mk_h_ca.get_input_periods(branch_name=hv_bn_ca)
                )
            ):
                hv_explicit_mk = np.ones(person.count, dtype=bool)
        ca_has_appraisal = (
            (home_value_cents >= 0) | hv_explicit_mk | (ca_appraisal_val64 > 0.0)
        )
        use_ca_assessed = (
            (state == states.CA)
            & (ca_assessed >= 0)
            & ((~ca_has_appraisal) | (ca_assessed_exact64 < ca_appraisal_val64))
        )
        home_value = where(
            use_va_tax,
            va_tax_assessed,
            where(use_ca_assessed, ca_assessed, home_market_value),
        )
        encumbrances = person("medicaid_ltss_home_encumbrances", period)
        encumbrances_cents = person("medicaid_ltss_home_encumbrances_cents", period)
        has_hv_cents = (home_value_cents >= 0) & (~use_va_tax) & (~use_ca_assessed)
        has_enc_cents = encumbrances_cents >= 0
        has_va_tax_res = use_va_tax & (va_tax_res != 0)
        has_ca_assessed_res = use_ca_assessed & (ca_assessed_res != 0)
        is_b8_precision_state = (
            (state == states.WY) | (state == states.VA) | (state == states.PA)
        )
        hv_res = np.asarray(
            person("medicaid_ltss_home_market_value_precision_residual", period),
            dtype=np.float32,
        )
        enc_res = np.asarray(
            person("medicaid_ltss_home_encumbrances_precision_residual", period),
            dtype=np.float32,
        )
        has_hv_res = (
            is_b8_precision_state & (~use_va_tax) & (~has_hv_cents) & (hv_res != 0)
        )
        has_enc_res = is_b8_precision_state & (~has_enc_cents) & (enc_res != 0)
        sim_vars = (
            person.simulation.tax_benefit_system.variables
            if getattr(person, "simulation", None) is not None
            else {}
        )
        hv_var = sim_vars.get("medicaid_ltss_home_market_value")
        enc_var = sim_vars.get("medicaid_ltss_home_encumbrances")
        hv_has_formula = hv_var is not None and (
            hv_var.get_formula(period) is not None
            or bool(getattr(hv_var, "adds", None))
            or bool(getattr(hv_var, "subtracts", None))
        )
        enc_has_formula = enc_var is not None and (
            enc_var.get_formula(period) is not None
            or bool(getattr(enc_var, "adds", None))
            or bool(getattr(enc_var, "subtracts", None))
        )
        from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_csra import (
            _probe_exact_formula_fractions,
            _residual_period_match,
        )

        (
            hv_res_ok,
            hv_zero_ok,
            _,
            hv_matched_res,
            hv_preserve_f32,
        ) = _residual_period_match(
            person,
            period,
            "medicaid_ltss_home_market_value",
            "medicaid_ltss_home_market_value_precision_residual",
            hv_has_formula,
        )
        if hv_matched_res is not None:
            hv_res = hv_matched_res
        (
            enc_res_ok,
            enc_zero_ok,
            _,
            enc_matched_res,
            enc_preserve_f32,
        ) = _residual_period_match(
            person,
            period,
            "medicaid_ltss_home_encumbrances",
            "medicaid_ltss_home_encumbrances_precision_residual",
            enc_has_formula,
        )
        if enc_matched_res is not None:
            enc_res = enc_matched_res
        hv_res_valid = (
            hv_res_ok
            & np.isfinite(hv_res)
            & (hv_res != 0.0)
            & (
                np.abs(hv_res.astype(np.float64))
                <= 0.51
                * np.spacing(np.abs(np.asarray(home_value, dtype=np.float32))).astype(
                    np.float64
                )
            )
        )
        enc_res_valid = (
            enc_res_ok
            & np.isfinite(enc_res)
            & (enc_res != 0.0)
            & (
                np.abs(enc_res.astype(np.float64))
                <= 0.51
                * np.spacing(np.abs(np.asarray(encumbrances, dtype=np.float32))).astype(
                    np.float64
                )
            )
        )
        ownership_share = person("medicaid_ltss_home_ownership_share", period)
        share_num = person("medicaid_ltss_home_ownership_share_numerator", period)
        share_den = person("medicaid_ltss_home_ownership_share_denominator", period)
        # Rational ownership shares carry forward across months per person
        # alongside medicaid_ltss_home_market_value, while a strictly newer
        # ordinary medicaid_ltss_home_ownership_share input supersedes an
        # earlier rational share for that person (honoring named branches and
        # sparse per-person inputs from situation_input).
        sim = getattr(person, "simulation", None)
        branch_name = getattr(sim, "branch_name", "default")
        n_people = len(np.asarray(ownership_share))
        eff_ownership_share = np.asarray(ownership_share, dtype=np.float64).copy()
        eff_share_num = np.asarray(share_num, dtype=np.int64).copy()
        eff_share_den = np.asarray(share_den, dtype=np.int64).copy()
        rat_latest = np.full(n_people, -1, dtype=np.int64)
        ord_latest = np.full(n_people, -1, dtype=np.int64)
        ord_override_latest = np.full(n_people, -1, dtype=np.int64)

        def _has_active_formula(var_name):
            if sim is None:
                return False
            v_obj = sim.tax_benefit_system.variables.get(var_name)
            h_obj = person.get_holder(var_name)
            return v_obj is not None and (
                (
                    v_obj.get_formula(period) is not None
                    and not _ltss_formula_returned_none(sim, h_obj, period)
                )
                or (
                    v_obj.get_formula(period) is None
                    and (
                        bool(getattr(v_obj, "adds", None))
                        or bool(getattr(v_obj, "subtracts", None))
                    )
                )
            )

        if sim is not None:
            from policyengine_core import periods as pe_periods

            def _period_ord(p):
                return p.start.year * 10000 + p.start.month * 100 + p.start.day

            def _parse_period(raw_p):
                if raw_p is None:
                    return None
                try:
                    return pe_periods.period(str(raw_p))
                except Exception:
                    return None

            def _branch_ancestors(sim_obj):
                names = []
                cur = sim_obj
                while cur is not None:
                    b = getattr(cur, "branch_name", "default")
                    if b not in names:
                        names.append(b)
                    cur = getattr(cur, "parent_branch", None)
                return names

            ancestor_branches = _branch_ancestors(sim)
            default_in_p = _parse_period(getattr(sim, "default_input_period", None))
            sit_people = (
                sim.situation_input.get("people", {})
                if isinstance(getattr(sim, "situation_input", None), dict)
                else {}
            )
            person_ids = list(getattr(person, "ids", ()))
            first_stored = getattr(
                getattr(sim, "_store_history", None), "_first_stored", {}
            )

            num_h = person.get_holder("medicaid_ltss_home_ownership_share_numerator")
            den_h = person.get_holder("medicaid_ltss_home_ownership_share_denominator")
            ord_h = person.get_holder("medicaid_ltss_home_ownership_share")
            num_periods_set = (
                set(num_h.get_input_periods(branch_name=branch_name))
                if num_h is not None
                else set()
            )

            def _explicit_mask(holder, var_name, p_in, arr_np, prior_rat_latest=None):
                # Any non-default branch or ancestor branch override written via
                # branch.set_input supplies a full vector; treat all elements as
                # explicit so child branches inherit parent branch overwrites.
                for anc_branch in ancestor_branches:
                    if (
                        anc_branch != "default"
                        and holder._get_array_from_storage(p_in, anc_branch) is not None
                    ):
                        return np.ones(n_people, dtype=bool), True
                # Persisted post-init set_input record (survives
                # drop_computed_arrays() and propagates to child branches).
                recorded_set = getattr(holder, "_ltss_set_inputs", None)
                if recorded_set:
                    for anc_branch in ancestor_branches:
                        if (anc_branch, p_in) in recorded_set:
                            return np.ones(n_people, dtype=bool), True
                # Fallback for direct CoreSimulation overwrites before any
                # drop_computed_arrays(): compare sequence number vs
                # _first_stored and persist on the holder.
                seq_map = getattr(
                    getattr(holder, "_memory_storage", None),
                    "_sequence_numbers",
                    {},
                )
                first_seq = first_stored.get(var_name, {}).get(p_in)
                for anc_branch in ancestor_branches:
                    cur_seq = seq_map.get(f"{anc_branch}:{p_in}")
                    if (
                        cur_seq is not None
                        and first_seq is not None
                        and cur_seq > first_seq
                    ):
                        rec = getattr(holder, "_ltss_set_inputs", None)
                        holder._ltss_set_inputs = (
                            frozenset(rec) if rec is not None else frozenset()
                        ) | {(anc_branch, p_in)}
                        return np.ones(n_people, dtype=bool), True
                if len(person_ids) == n_people and sit_people:
                    base_keys = list(sit_people.keys())
                    n_base = len(base_keys)
                    is_axes_expanded = (
                        n_base > 0
                        and n_people >= n_base
                        and n_people % n_base == 0
                        and all(
                            person_ids[i] == f"{base_keys[i % n_base]}{i // n_base}"
                            for i in range(n_people)
                        )
                    )
                    mask = np.zeros(n_people, dtype=bool)
                    any_sit_for_period = False
                    for idx, pid in enumerate(person_ids):
                        orig_pid = base_keys[idx % n_base] if is_axes_expanded else pid
                        p_data = sit_people.get(orig_pid)
                        if not isinstance(p_data, dict):
                            continue
                        if var_name not in p_data:
                            continue
                        v_in = p_data.get(var_name)
                        if v_in is None:
                            continue
                        if isinstance(v_in, dict):
                            for k, val in v_in.items():
                                if val is None:
                                    continue
                                pk = _parse_period(k)
                                if pk is not None and (
                                    pk == p_in
                                    or (
                                        p_in.unit == YEAR
                                        and pk.unit == YEAR
                                        and pk.start.year == p_in.start.year
                                    )
                                ):
                                    mask[idx] = True
                                    any_sit_for_period = True
                                    break
                        elif default_in_p is not None and (
                            default_in_p == p_in
                            or (
                                p_in.unit == YEAR
                                and default_in_p.unit == YEAR
                                and default_in_p.start.year == p_in.start.year
                            )
                        ):
                            mask[idx] = True
                            any_sit_for_period = True
                    if is_axes_expanded:
                        axes = sim.situation_input.get("axes")
                        if isinstance(axes, (list, tuple)):
                            for ax_group in axes:
                                if not isinstance(ax_group, (list, tuple)):
                                    continue
                                for ax in ax_group:
                                    if (
                                        isinstance(ax, dict)
                                        and ax.get("name") == var_name
                                    ):
                                        ax_p = _parse_period(
                                            ax.get("period")
                                            or getattr(
                                                sim, "default_input_period", None
                                            )
                                        )
                                        if ax_p is not None and (
                                            ax_p == p_in
                                            or (
                                                p_in.unit == YEAR
                                                and ax_p.unit == YEAR
                                                and ax_p.start.year == p_in.start.year
                                            )
                                        ):
                                            ax_idx = int(ax.get("index", 0))
                                            if 0 <= ax_idx < n_base:
                                                mask[ax_idx::n_base] = True
                                                any_sit_for_period = True
                    if var_name in (
                        "medicaid_ltss_home_ownership_share",
                        "medicaid_ltss_home_ownership_share_numerator",
                        "medicaid_ltss_home_ownership_share_denominator",
                    ):
                        marker_h = person.get_holder(f"{var_name}_explicit_marker")
                        marker_arr = (
                            marker_h.get_array(p_in, branch_name=branch_name)
                            if marker_h is not None
                            else None
                        )
                        if marker_arr is not None:
                            m_raw = np.asarray(marker_arr, dtype=np.int64)
                            if np.any(m_raw == 2):
                                return np.ones(n_people, dtype=bool), True
                    if any_sit_for_period:
                        default_val = holder.variable.default_value
                        omitted = ~mask
                        if np.any(omitted) and np.any(arr_np[omitted] != default_val):
                            return np.ones(n_people, dtype=bool), True
                        return mask, False
                    if var_name in (
                        "medicaid_ltss_home_ownership_share",
                        "medicaid_ltss_home_ownership_share_numerator",
                        "medicaid_ltss_home_ownership_share_denominator",
                    ):
                        if marker_arr is not None:
                            m_mask = m_raw != 0
                            omitted = ~m_mask
                            if np.any(omitted) and np.any(
                                arr_np[omitted] != holder.variable.default_value
                            ):
                                return np.ones(n_people, dtype=bool), True
                            return m_mask, False
                        return np.ones(n_people, dtype=bool), True
                    return np.ones(n_people, dtype=bool), True
                # When built via SimulationBuilder without situation_input (e.g.
                # YAML test runner or standalone SimulationBuilder):
                # preprocess_situation records explicit slots for sparse
                # home-ownership inputs in internal *_explicit_marker variables;
                # post-build set_input periods have no marker array and are
                # treated as dense explicit overrides across all rows.
                default_val = holder.variable.default_value
                if var_name in (
                    "medicaid_ltss_home_ownership_share",
                    "medicaid_ltss_home_ownership_share_numerator",
                    "medicaid_ltss_home_ownership_share_denominator",
                ):
                    marker_h = person.get_holder(f"{var_name}_explicit_marker")
                    marker_arr = (
                        marker_h.get_array(p_in, branch_name=branch_name)
                        if marker_h is not None
                        else None
                    )
                    if marker_arr is not None:
                        m_raw = np.asarray(marker_arr, dtype=np.int64)
                        m_mask = m_raw != 0
                        is_post_override = False
                        if np.any(m_raw == 2):
                            is_post_override = True
                        omitted = ~m_mask
                        if np.any(omitted) and np.any(arr_np[omitted] != default_val):
                            return np.ones(n_people, dtype=bool), True
                        return m_mask, is_post_override
                    return np.ones(n_people, dtype=bool), True
                non_default = arr_np != default_val
                if np.any(non_default):
                    return non_default, False
                return np.ones(n_people, dtype=bool), True

            cur_ord = _period_ord(period)
            num_reformed = _has_active_formula(
                "medicaid_ltss_home_ownership_share_numerator"
            )
            den_reformed = _has_active_formula(
                "medicaid_ltss_home_ownership_share_denominator"
            )
            ord_reformed = _has_active_formula("medicaid_ltss_home_ownership_share")
            num_reset_latest = np.full(n_people, -1, dtype=np.int64)
            num_nonclear_latest = np.full(n_people, -1, dtype=np.int64)
            den_reset_latest = np.full(n_people, -1, dtype=np.int64)
            den_nonclear_latest = np.full(n_people, -1, dtype=np.int64)
            if num_h is not None and not num_reformed:
                tracked_num = np.full(n_people, -1, dtype=np.int64)
                in_periods = sorted(
                    [
                        p_in
                        for p_in in num_h.get_input_periods(branch_name=branch_name)
                        if _period_ord(p_in) <= cur_ord
                    ],
                    key=_period_ord,
                )
                for p_in in in_periods:
                    p_ord = _period_ord(p_in)
                    arr = num_h.get_array(p_in, branch_name=branch_name)
                    if arr is not None:
                        arr_np = np.asarray(arr, dtype=np.int64)
                        exp_mask, _ = _explicit_mask(
                            num_h,
                            "medicaid_ltss_home_ownership_share_numerator",
                            p_in,
                            arr_np,
                        )
                        tracked_num = np.where(exp_mask, arr_np, tracked_num)
                        num_nonclear_latest = np.where(
                            exp_mask & (arr_np != -1),
                            np.maximum(num_nonclear_latest, p_ord),
                            num_nonclear_latest,
                        )
                        num_reset_latest = np.where(
                            exp_mask & (arr_np == -1),
                            np.maximum(num_reset_latest, p_ord),
                            num_reset_latest,
                        )
                        rat_latest = np.where(
                            exp_mask & (arr_np != -1),
                            np.maximum(rat_latest, p_ord),
                            rat_latest,
                        )
                if in_periods:
                    eff_share_num = tracked_num
            if den_h is not None and not den_reformed:
                tracked_den = np.zeros(n_people, dtype=np.int64)
                in_periods = sorted(
                    [
                        p_in
                        for p_in in den_h.get_input_periods(branch_name=branch_name)
                        if _period_ord(p_in) <= cur_ord
                    ],
                    key=_period_ord,
                )
                for p_in in in_periods:
                    p_ord = _period_ord(p_in)
                    arr = den_h.get_array(p_in, branch_name=branch_name)
                    if arr is not None:
                        arr_np = np.asarray(arr, dtype=np.int64)
                        exp_mask, _ = _explicit_mask(
                            den_h,
                            "medicaid_ltss_home_ownership_share_denominator",
                            p_in,
                            arr_np,
                        )
                        tracked_den = np.where(exp_mask, arr_np, tracked_den)
                        den_nonclear_latest = np.where(
                            exp_mask & (arr_np != 0),
                            np.maximum(den_nonclear_latest, p_ord),
                            den_nonclear_latest,
                        )
                        den_reset_latest = np.where(
                            exp_mask & (arr_np == 0),
                            np.maximum(den_reset_latest, p_ord),
                            den_reset_latest,
                        )
                        rat_latest = np.where(
                            exp_mask & (arr_np != 0),
                            np.maximum(rat_latest, p_ord),
                            rat_latest,
                        )
                if in_periods:
                    eff_share_den = tracked_den
            # If a later month explicitly resets numerator to -1 (strictly
            # after the latest non-clear denominator) or resets denominator to 0
            # (strictly after the latest non-clear numerator), clear the
            # stale prior companion component so (a) carried ordinary shares
            # take over when both sides are cleared, (b) a subsequent
            # half-pair (e.g. August num=1 after a July num=-1 reset) cannot
            # reuse a pre-reset stale denominator and fails closed, and (c) a
            # prior reset never erases a newer invalid companion (e.g. -2).
            if not den_reformed:
                num_cleared_prior_den = (num_reset_latest >= 0) & (
                    num_reset_latest > den_nonclear_latest
                )
                eff_share_den = np.where(num_cleared_prior_den, 0, eff_share_den)
            if not num_reformed:
                den_cleared_prior_num = (den_reset_latest >= 0) & (
                    den_reset_latest > num_nonclear_latest
                )
                eff_share_num = np.where(den_cleared_prior_num, -1, eff_share_num)
            fully_cleared = (eff_share_num == -1) & (eff_share_den == 0)
            rat_latest = np.where(fully_cleared, -1, rat_latest)
            if ord_h is not None and not ord_reformed:
                tracked_ord = np.zeros(n_people, dtype=np.float64)
                in_periods = sorted(
                    [
                        p_in
                        for p_in in ord_h.get_input_periods(branch_name=branch_name)
                        if _period_ord(p_in) <= cur_ord
                    ],
                    key=_period_ord,
                )
                for p_in in in_periods:
                    p_ord = _period_ord(p_in)
                    arr = ord_h.get_array(p_in, branch_name=branch_name)
                    if arr is not None:
                        arr_np = np.asarray(arr, dtype=np.float64)
                        exp_mask, is_override = _explicit_mask(
                            ord_h,
                            "medicaid_ltss_home_ownership_share",
                            p_in,
                            arr_np,
                            prior_rat_latest=rat_latest,
                        )
                        tracked_ord = np.where(exp_mask, arr_np, tracked_ord)
                        ord_latest = np.where(
                            exp_mask,
                            np.maximum(ord_latest, p_ord),
                            ord_latest,
                        )
                        if is_override:
                            ord_override_latest = np.where(
                                exp_mask,
                                np.maximum(ord_override_latest, p_ord),
                                ord_override_latest,
                            )
                if in_periods:
                    eff_ownership_share = tracked_ord
        ownership_share = eff_ownership_share.astype(np.float32)
        share_num = eff_share_num
        share_den = eff_share_den
        ordinary_supersedes_rational = (
            (ord_latest > rat_latest) & (ord_latest >= 0)
        ) | ((ord_override_latest >= rat_latest) & (ord_override_latest >= 0))
        has_rational_share = ((share_num != -1) | (share_den != 0)) & (
            ~ordinary_supersedes_rational
        )
        valid_rational_share = (
            (share_num >= 0) & (share_den > 0) & (share_num <= share_den)
        )
        valid_float_share = (ownership_share >= 0) & (ownership_share <= 1)
        valid_individual_share = where(
            has_rational_share, valid_rational_share, valid_float_share
        )

        def _currency_to_exact_fraction(
            raw_val32,
            allow_unique_above_131k=False,
            raw_res32=0.0,
            use_res=False,
            exact_zero=False,
            preserve_f64=None,
        ):
            from fractions import Fraction

            val32 = np.float32(raw_val32)
            val64 = float(val32)
            if use_res:
                exact64 = val64 + float(np.float32(raw_res32))
                rounded2 = round(exact64, 2)
                if abs(exact64 - rounded2) <= 1e-5:
                    return Fraction(f"{rounded2:.2f}")
                return Fraction(f"{exact64:.6f}")
            if preserve_f64 is not None:
                if isinstance(preserve_f64, Fraction):
                    return preserve_f64
                return Fraction(float(preserve_f64))
            if exact_zero:
                return Fraction(val64)
            rounded2 = round(val64, 2)
            if (
                (allow_unique_above_131k or float(0.5 * np.spacing(abs(val32))) < 0.005)
                and np.float32(rounded2) == val32
                and np.float32(round(rounded2 - 0.01, 2)) != val32
                and np.float32(round(rounded2 + 0.01, 2)) != val32
            ):
                return Fraction(f"{rounded2:.2f}")
            return Fraction(val64)

        # Legacy float32 path preserves Batch 2 behavior bit-for-bit when
        # exact rational share inputs are not supplied.
        # DSSM 20320.7.C: spouses are one owner. These inputs remain each
        # spouse's individual share in the same home, not repeated couple
        # totals. Third-party owners' shares are not in the marital unit.
        marital_ownership_share = person.marital_unit.sum(ownership_share)
        valid_marital_ownership_share = (
            (person.marital_unit.sum(~valid_float_share) == 0)
            & (marital_ownership_share >= 0)
            & (marital_ownership_share <= 1)
        )
        valid_legacy_share = where(
            state == states.DE,
            valid_marital_ownership_share,
            valid_float_share,
        )
        effective_legacy_share = where(
            state == states.DE, marital_ownership_share, ownership_share
        )
        applicant_home_equity = (
            max_(home_value - encumbrances, 0) * effective_legacy_share
        )
        within_limit = valid_legacy_share & (applicant_home_equity <= home_equity_limit)
        # When exact rational share inputs are supplied, evaluate share
        # validation (<= 1), net equity subtraction, and equity <= limit using
        # exact Python Fractions with zero floating-point rounding.
        is_de = state == states.DE
        is_exact_fraction_state = (
            (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.TN)
            | (state == states.NM)
        )
        any_exact_in_unit = (
            person.marital_unit.sum(has_rational_share | has_hv_cents | has_enc_cents)
            > 0
        )
        use_exact_fraction = (
            np.where(
                is_de,
                any_exact_in_unit,
                has_rational_share
                | has_hv_cents
                | has_enc_cents
                | is_exact_fraction_state,
            )
            | use_va_tax
            | has_ca_assessed_res
            | has_hv_res
            | has_enc_res
            | (state == states.MO)
        )
        if np.any(use_exact_fraction):
            from fractions import Fraction

            within_limit = np.array(within_limit, dtype=bool, copy=True)
            hv_arr = np.asarray(home_value, dtype=np.float32)
            enc_arr = np.asarray(encumbrances, dtype=np.float32)
            hv_res_arr = np.asarray(hv_res, dtype=np.float32)
            has_hv_res_arr = np.asarray(has_hv_res, dtype=bool)
            va_tax_res_arr = np.asarray(va_tax_res, dtype=np.float32)
            has_va_tax_res_arr = np.asarray(has_va_tax_res, dtype=bool)
            ca_assessed_res_arr = np.asarray(ca_assessed_res, dtype=np.float32)
            has_ca_assessed_res_arr = np.asarray(has_ca_assessed_res, dtype=bool)
            enc_res_arr = np.asarray(enc_res, dtype=np.float32)
            has_enc_res_arr = np.asarray(has_enc_res, dtype=bool)
            hv_res_valid_arr = np.asarray(hv_res_valid, dtype=bool)
            enc_res_valid_arr = np.asarray(enc_res_valid, dtype=bool)
            hv_cents_arr = np.asarray(home_value_cents, dtype=np.int64)
            enc_cents_arr = np.asarray(encumbrances_cents, dtype=np.int64)
            has_hv_cents_arr = np.asarray(has_hv_cents, dtype=bool)
            has_enc_cents_arr = np.asarray(has_enc_cents, dtype=bool)
            share_num_arr = np.asarray(share_num, dtype=np.int64)
            share_den_arr = np.asarray(share_den, dtype=np.int64)
            own_arr = np.asarray(ownership_share, dtype=np.float32)
            has_rat_arr = np.asarray(has_rational_share, dtype=bool)
            valid_ind_arr = np.asarray(valid_individual_share, dtype=bool)
            is_de_arr = np.asarray(is_de, dtype=bool)
            is_batch4_arr = np.asarray(
                (state == states.AZ) | (state == states.TN) | (state == states.NM),
                dtype=bool,
            )
            mu_ids = np.asarray(
                person.marital_unit.project(np.arange(person.marital_unit.count))
            )
            limit_broadcast = np.broadcast_to(home_equity_limit64, hv_arr.shape)
            hv_exact_zero_arr = np.broadcast_to(
                (hv_res_ok & (hv_res_arr == 0.0)) | hv_preserve_f32, hv_arr.shape
            )
            enc_exact_zero_arr = np.broadcast_to(
                (enc_res_ok & (enc_res_arr == 0.0)) | enc_preserve_f32, enc_arr.shape
            )
            hv_preserve_arr = np.broadcast_to(hv_preserve_f32, hv_arr.shape)
            enc_preserve_arr = np.broadcast_to(enc_preserve_f32, enc_arr.shape)
            if np.any(hv_preserve_arr):
                hv_probe64, hv_probe_fracs = _probe_exact_formula_fractions(
                    person,
                    period,
                    parameters,
                    "medicaid_ltss_home_market_value",
                    hv_arr,
                )
            else:
                hv_probe64, hv_probe_fracs = (None, None)
            if np.any(enc_preserve_arr):
                enc_probe64, enc_probe_fracs = _probe_exact_formula_fractions(
                    person,
                    period,
                    parameters,
                    "medicaid_ltss_home_encumbrances",
                    enc_arr,
                )
            else:
                enc_probe64, enc_probe_fracs = (None, None)
            for idx in np.flatnonzero(use_exact_fraction):
                if is_de_arr[idx]:
                    unit_members = np.flatnonzero(mu_ids == mu_ids[idx])
                    if not np.all(valid_ind_arr[unit_members]):
                        within_limit[idx] = False
                        continue
                    total_share = Fraction(0, 1)
                    for m in unit_members:
                        if has_rat_arr[m]:
                            total_share += Fraction(
                                int(share_num_arr[m]), int(share_den_arr[m])
                            )
                        else:
                            val32 = np.float32(own_arr[m])
                            total_share += Fraction(str(val32))
                    if total_share < 0 or total_share > 1:
                        within_limit[idx] = False
                        continue
                else:
                    if not valid_ind_arr[idx]:
                        within_limit[idx] = False
                        continue
                    if has_rat_arr[idx]:
                        total_share = Fraction(
                            int(share_num_arr[idx]), int(share_den_arr[idx])
                        )
                    else:
                        total_share = Fraction(str(np.float32(own_arr[idx])))
                lim_val = float(limit_broadcast[idx])
                if is_de_arr[idx]:
                    hv_cent_members = [m for m in unit_members if has_hv_cents_arr[m]]
                    enc_cent_members = [m for m in unit_members if has_enc_cents_arr[m]]
                    use_hv_cents = bool(hv_cent_members)
                    hv_cents_val = (
                        int(max(hv_cents_arr[m] for m in hv_cent_members))
                        if use_hv_cents
                        else 0
                    )
                    use_enc_cents = bool(enc_cent_members)
                    enc_cents_val = (
                        int(max(enc_cents_arr[m] for m in enc_cent_members))
                        if use_enc_cents
                        else 0
                    )
                    hv_f32_src = (
                        np.float32(0.0)
                        if use_hv_cents
                        else (
                            np.float32(np.nan)
                            if any(np.isnan(hv_arr[m]) for m in unit_members)
                            else max(
                                (hv_arr[m] for m in unit_members), default=hv_arr[idx]
                            )
                        )
                    )
                    enc_f32_src = (
                        np.float32(0.0)
                        if use_enc_cents
                        else (
                            np.float32(np.nan)
                            if any(np.isnan(enc_arr[m]) for m in unit_members)
                            else max(
                                (enc_arr[m] for m in unit_members), default=enc_arr[idx]
                            )
                        )
                    )
                else:
                    use_hv_cents = bool(has_hv_cents_arr[idx])
                    hv_cents_val = int(hv_cents_arr[idx]) if use_hv_cents else 0
                    use_enc_cents = bool(has_enc_cents_arr[idx])
                    enc_cents_val = int(enc_cents_arr[idx]) if use_enc_cents else 0
                    hv_f32_src = hv_arr[idx]
                    enc_f32_src = enc_arr[idx]
                hv_val = (
                    float(hv_cents_val) / 100.0 if use_hv_cents else float(hv_f32_src)
                )
                enc_val = (
                    float(enc_cents_val) / 100.0
                    if use_enc_cents
                    else float(enc_f32_src)
                )
                if np.isnan(lim_val) or np.isnan(hv_val) or np.isnan(enc_val):
                    within_limit[idx] = False
                    continue
                if np.isinf(hv_val) or np.isinf(enc_val):
                    net_inf = hv_val - enc_val
                    if np.isnan(net_inf):
                        within_limit[idx] = False
                    elif net_inf <= 0.0:
                        within_limit[idx] = lim_val >= 0.0
                    else:
                        within_limit[idx] = (total_share == 0 and lim_val >= 0.0) or (
                            np.isinf(lim_val) and lim_val > 0
                        )
                    continue
                if np.isinf(lim_val):
                    within_limit[idx] = lim_val > 0
                    continue
                allow_hi = bool(is_batch4_arr[idx])
                hv_exact_zero = bool(allow_hi and hv_exact_zero_arr[idx])
                enc_exact_zero = bool(allow_hi and enc_exact_zero_arr[idx])
                hv_p64 = (
                    (
                        hv_probe_fracs[idx]
                        if (
                            hv_probe_fracs is not None
                            and hv_probe_fracs[idx] is not None
                        )
                        else hv_probe64[idx]
                    )
                    if (allow_hi and hv_probe64 is not None and hv_preserve_arr[idx])
                    else None
                )
                enc_p64 = (
                    (
                        enc_probe_fracs[idx]
                        if (
                            enc_probe_fracs is not None
                            and enc_probe_fracs[idx] is not None
                        )
                        else enc_probe64[idx]
                    )
                    if (allow_hi and enc_probe64 is not None and enc_preserve_arr[idx])
                    else None
                )
                hv_frac = (
                    Fraction(hv_cents_val, 100)
                    if use_hv_cents
                    else (
                        Fraction(
                            f"{float(hv_arr[idx]) + float(va_tax_res_arr[idx]):.2f}"
                        )
                        if has_va_tax_res_arr[idx]
                        else (
                            Fraction(
                                f"{float(hv_arr[idx]) + float(ca_assessed_res_arr[idx]):.2f}"
                            )
                            if has_ca_assessed_res_arr[idx]
                            else (
                                Fraction(
                                    f"{float(hv_arr[idx]) + float(hv_res_arr[idx]):.2f}"
                                )
                                if has_hv_res_arr[idx]
                                else _currency_to_exact_fraction(
                                    hv_f32_src,
                                    allow_hi,
                                    hv_res_arr[idx],
                                    bool(hv_res_valid_arr[idx]),
                                    exact_zero=hv_exact_zero,
                                    preserve_f64=hv_p64,
                                )
                            )
                        )
                    )
                )
                enc_frac = (
                    Fraction(enc_cents_val, 100)
                    if use_enc_cents
                    else (
                        Fraction(f"{float(enc_arr[idx]) + float(enc_res_arr[idx]):.2f}")
                        if has_enc_res_arr[idx]
                        else _currency_to_exact_fraction(
                            enc_f32_src,
                            allow_hi,
                            enc_res_arr[idx],
                            bool(enc_res_valid_arr[idx]),
                            exact_zero=enc_exact_zero,
                            preserve_f64=enc_p64,
                        )
                    )
                )
                net_frac = max(hv_frac - enc_frac, Fraction(0, 1))
                limit_frac = Fraction(str(lim_val))
                within_limit[idx] = (net_frac * total_share) <= limit_frac
        # 42 USC 1396p(f)(2) and (f)(4) make the payment bar inapplicable
        # regardless of the equity amount, so these exceptions do not depend
        # on a valid ownership share. Under 42 USC 1396p(f), CMS SMD-14-001
        # p. 5, and Oregon SPA OR-23-0040 p. 4 (covering hospital swing-bed
        # NF care), Oregon's dependent-relative exemption under OAR
        # 461-145-0220(2)(a)(B)(i) requires an explicit acute-care-only
        # determination and never bypasses the federal LTSS payment bar.
        or_dependent_relative = (
            (state == states.OR)
            & person("or_medicaid_ltss_is_acute_care_only_determination", period)
            & person("or_medicaid_ltss_home_occupied_by_dependent_relative", period)
        )
        # 42 USC 1396p(f)(1)(A) & CMS DRA enclosure (p. 23) limit the
        # substantial home-equity payment bar to nursing-facility and other
        # long-term care services; acute-only hospital stays in Indiana,
        # Tennessee (TennCare Policy 115.015), New Mexico (8.281.400.10
        # NMAC), South Dakota (State Plan Attachment 2.6-A Supplement 17,
        # requiring sd_medicaid_ltss_is_acute_care_only_hospital_stay=True so
        # hospital swing-bed LTSS stays remain subject to § 1396p(f) per the
        # SD Swing Bed Manual p. 2), and Mississippi (23 Miss. Admin. Code
        # Pt. 105, R. 6.3(A)(2), requiring
        # ms_medicaid_ltss_is_acute_care_only_hospital_stay=True so hospital
        # swing-bed LTSS stays under MS DOM Eligibility Manual Ch. 500
        # § 500.12 (p. 101) remain subject to § 1396p(f)), and Kentucky
        # (907 KAR 20:025 § 1(4): acute-care-only hospital stays provide no
        # LTSS and are exempt from § 1396p(f), whereas Kentucky classifies
        # certified hospital swing beds as nursing facilities under 907 KAR
        # 1:022 § 1(10)(b), so callers must set
        # medicaid_ltss_is_hospital_inpatient=False for KY nursing-level
        # swing-bed residents) provide no LTSS and are exempt from § 1396p(f),
        # whereas temporary hospitalizations of NF or ICF/IID residents /
        # bed-hold stays remain subject to § 1396p(f).
        raw_hosp = ltss_is_hospital_inpatient_at(person, period, parameters)
        branch_name = getattr(person.simulation, "branch_name", "default")
        hosp_holder = (
            person.get_holder("medicaid_ltss_is_hospital_inpatient")
            if getattr(person, "simulation", None) is not None
            else None
        )
        hosp_periods = (
            hosp_holder.get_input_periods(branch_name=branch_name)
            if hosp_holder is not None
            else ()
        )
        in_hosp_flag = (
            raw_hosp
            if (
                _has_active_formula("medicaid_ltss_is_hospital_inpatient")
                or period in hosp_periods
                or period.this_year in hosp_periods
            )
            else False
        )
        is_temp_hosp_from_ltss_facility = person(
            "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
            period,
        ) | person(
            "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
            period,
        )
        acute_hospital_only_exempt = (
            ((state == states.IN) & in_hosp_flag)
            | (
                ((state == states.TN) | (state == states.NM))
                & (~is_temp_hosp_from_ltss_facility)
                & in_hosp_flag
            )
            | (
                (state == states.SD)
                & person("sd_medicaid_ltss_is_acute_care_only_hospital_stay", period)
                & raw_hosp
            )
            | (
                (state == states.MS)
                & person("ms_medicaid_ltss_is_acute_care_only_hospital_stay", period)
                & raw_hosp
            )
            | ((state == states.KY) & raw_hosp)
            | ((state == states.IA) & raw_hosp)
            | ((state == states.WY) & raw_hosp)
            | ((state == states.VA) & raw_hosp)
            | ((state == states.MI) & raw_hosp)
            | ((state == states.WI) & raw_hosp)
            | ((state == states.RI) & raw_hosp)
            | ((state == states.LA) & raw_hosp)
            | ((state == states.WV) & raw_hosp)
            | ((state == states.MD) & raw_hosp)
            | ((state == states.NC) & raw_hosp)
            | ((state == states.KS) & (~is_temp_hosp_from_ltss_facility) & raw_hosp)
            | ((state == states.NE) & raw_hosp)
            | ((state == states.UT) & raw_hosp)
            | ((state == states.MT) & raw_hosp)
            | ((state == states.ND) & raw_hosp)
            | ((state == states.MA) & raw_hosp)
            | ((state == states.MN) & raw_hosp)
            | ((state == states.MO) & raw_hosp)
            | ((state == states.CT) & raw_hosp)
            | ((state == states.IL) & raw_hosp)
            | ((state == states.ME) & raw_hosp)
            | ((state == states.NH) & raw_hosp)
            | ((state == states.VT) & raw_hosp)
            | ((state == states.HI) & raw_hosp)
            | ((state == states.CA) & raw_hosp)
            | ((state == states.NY) & raw_hosp)
            | ((state == states.DC) & raw_hosp)
            | (
                (state == states.NV)
                & ~person(
                    "nv_medicaid_ltss_receives_nursing_facility_swing_bed_services",
                    period,
                )
                & raw_hosp
            )
            | (
                (state == states.SC)
                & person("sc_medicaid_ltss_is_acute_care_only_hospital_stay", period)
                & raw_hosp
            )
        )
        # Louisiana LDH H-841.4(D) & 42 U.S.C. § 1396p(f)(1)(A): full-month
        # Medicare SNF coinsurance determinations are exempt from the Medicaid
        # vendor-payment substantial home-equity bar.
        la_snf_coinsurance_exempt = (state == states.LA) & person(
            "la_medicaid_ltss_medicare_snf_full_month_coinsurance", period
        )
        # Deficit Reduction Act of 2005 § 6014(b) (P.L. 109-171, 120 Stat. 65):
        # nationally, beneficiaries whose eligibility for LTSS is based on an
        # application filed before January 1, 2006 (with uninterrupted
        # eligibility) are exempt from the 42 U.S.C. § 1396p(f) home-equity bar.
        pre_2006_grandfathered_exempt = person(
            "medicaid_ltss_grandfathered_pre_2006_home_equity", period
        )
        # Candidate: us-mt:medicaid-ltss-home-equity-child-age
        # 42 U.S.C. § 1396p(f)(2)(B) exempts a home occupied by a resident child
        # under age 21, governing over Montana CMA 402-1 p. 8 ("minor" child).
        # Candidate: us-ct:medicaid-ltss-home-equity-partnership-exception
        # 42 U.S.C. § 1396p(f)(1)-(3) enumerated statutory home-equity
        # exceptions govern over Connecticut OPM Partnership home-equity
        # offset guidance and CT UPM § 4030.20(E)(4). Likewise, California's
        # state-law pre-certification flag (ca_medicaid_ltss_home_equity_pre_certification_exempt)
        # does NOT bypass federal 42 U.S.C. § 1396p(f); callers representing a
        # federally granted hardship waiver must set
        # medicaid_ltss_home_equity_hardship_waiver = True.
        exception = (
            (
                add(
                    person,
                    period,
                    [
                        "medicaid_ltss_home_occupied_by_spouse",
                        "medicaid_ltss_home_occupied_by_child_under_21",
                        "medicaid_ltss_home_occupied_by_blind_or_disabled_child",
                        "medicaid_ltss_home_equity_hardship_waiver",
                    ],
                )
                > 0
            )
            | or_dependent_relative
            | acute_hospital_only_exempt
            | la_snf_coinsurance_exempt
            | pre_2006_grandfathered_exempt
        )

        return exception | within_limit
