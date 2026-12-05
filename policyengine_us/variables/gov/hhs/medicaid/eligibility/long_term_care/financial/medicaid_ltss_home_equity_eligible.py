from policyengine_us.model_api import *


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
        "2026; pre-July 1, 2006 continuous-eligibility grandfathering is "
        "unmodeled), Tennessee (Tenn. Comp. R. & Regs. "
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
        "continuous-eligibility grandfathering is modeled via "
        "medicaid_ltss_grandfathered_pre_2006_home_equity (including for "
        "Ohio under 5160:1-6-02.1(F) and Oregon under OAR "
        "461-145-0220(2)(a)); Florida's later state-specific pre-November 1, "
        "2007 grandfathering date under 65A-1.712(5)(a) remains unmodeled. "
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
        elects_federal_maximum = (
            (state == states.WA) | (state == states.NJ) | (state == states.CO)
        )
        nm_grandfathered_limit = (
            p.financial.nm.home_equity.grandfathered_pre_march_2018_limit
        )
        base_home_equity_limit = where(
            elects_federal_maximum,
            p.home_equity.limit,
            min_(p.home_equity.minimum_limit, p.home_equity.limit),
        )
        home_equity_limit = where(
            nm_grandfathered,
            nm_grandfathered_limit,
            base_home_equity_limit,
        )
        home_equity_limit64 = np.where(
            nm_grandfathered,
            float(nm_grandfathered_limit),
            np.where(
                elects_federal_maximum,
                float(p.home_equity.limit),
                np.minimum(
                    float(p.home_equity.minimum_limit), float(p.home_equity.limit)
                ),
            ),
        )
        home_value = person("medicaid_ltss_home_market_value", period)
        encumbrances = person("medicaid_ltss_home_encumbrances", period)
        home_value_cents = person("medicaid_ltss_home_market_value_cents", period)
        encumbrances_cents = person("medicaid_ltss_home_encumbrances_cents", period)
        has_hv_cents = home_value_cents >= 0
        has_enc_cents = encumbrances_cents >= 0
        ownership_share = person("medicaid_ltss_home_ownership_share", period)
        share_num = person("medicaid_ltss_home_ownership_share_numerator", period)
        share_den = person("medicaid_ltss_home_ownership_share_denominator", period)
        has_rational_share = (share_num >= 0) | (share_den != 0)
        valid_rational_share = (
            (share_num >= 0) & (share_den > 0) & (share_num <= share_den)
        )
        valid_float_share = (ownership_share >= 0) & (ownership_share <= 1)
        valid_individual_share = where(
            has_rational_share, valid_rational_share, valid_float_share
        )

        def _currency_to_exact_fraction(raw_val32):
            from fractions import Fraction

            val32 = np.float32(raw_val32)
            val64 = float(val32)
            rounded2 = round(val64, 2)
            if (
                float(0.5 * np.spacing(abs(val32))) < 0.005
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
        is_batch3_exact = (
            (state == states.GA) | (state == states.IN) | (state == states.ID)
        )
        any_exact_in_unit = (
            person.marital_unit.sum(has_rational_share | has_hv_cents | has_enc_cents)
            > 0
        )
        use_exact_fraction = np.where(
            is_de,
            any_exact_in_unit,
            has_rational_share | has_hv_cents | has_enc_cents | is_batch3_exact,
        )
        if np.any(use_exact_fraction):
            from fractions import Fraction

            within_limit = np.array(within_limit, dtype=bool, copy=True)
            hv_arr = np.asarray(home_value, dtype=np.float32)
            enc_arr = np.asarray(encumbrances, dtype=np.float32)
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
            mu_ids = np.asarray(
                person.marital_unit.project(np.arange(person.marital_unit.count))
            )
            limit_broadcast = np.broadcast_to(home_equity_limit64, hv_arr.shape)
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
                hv_frac = (
                    Fraction(hv_cents_val, 100)
                    if use_hv_cents
                    else _currency_to_exact_fraction(hv_f32_src)
                )
                enc_frac = (
                    Fraction(enc_cents_val, 100)
                    if use_enc_cents
                    else _currency_to_exact_fraction(enc_f32_src)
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
        # swing-bed residents) provide no LTSS and are exempt
        # from § 1396p(f).
        acute_hospital_only_exempt = (
            (state == states.IN)
            | (state == states.TN)
            | (state == states.NM)
            | (
                (state == states.SD)
                & person("sd_medicaid_ltss_is_acute_care_only_hospital_stay", period)
            )
            | (
                (state == states.MS)
                & person("ms_medicaid_ltss_is_acute_care_only_hospital_stay", period)
            )
            | (state == states.KY)
        ) & person("medicaid_ltss_is_hospital_inpatient", period)
        # DRA § 6014(b) (P.L. 109-171): federal home-equity grandfathering for
        # applicants who filed before January 1, 2006 with uninterrupted
        # eligibility.
        pre_2006_grandfathered = person(
            "medicaid_ltss_grandfathered_pre_2006_home_equity", period
        )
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
            | pre_2006_grandfathered
        )

        return exception | within_limit
