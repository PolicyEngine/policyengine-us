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
        "equity above the federal minimum fails closed) apply the "
        "CPI-indexed federal minimum, which from 2028 cannot exceed the "
        "$1,000,000 non-agricultural maximum set by P.L. 119-21 section "
        "71108. Pre-2006/2007 continuous-eligibility grandfathering "
        "exemptions (Florida pre-November 1, 2007 under 65A-1.712(5)(a); "
        "Ohio pre-January 1, 2006 under 5160:1-6-02.1(F); Oregon "
        "pre-January 1, 2006 under OAR 461-145-0220(2)(a)) are unmodeled. "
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
        "supplied in whole dollars or float32-exact amounts."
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
        elects_federal_maximum = (
            (state == states.WA) | (state == states.NJ) | (state == states.CO)
        )
        home_equity_limit = where(
            elects_federal_maximum,
            p.home_equity.limit,
            min_(p.home_equity.minimum_limit, p.home_equity.limit),
        )
        home_value = person("medicaid_ltss_home_market_value", period)
        encumbrances = person("medicaid_ltss_home_encumbrances", period)
        ownership_share = person("medicaid_ltss_home_ownership_share", period)
        valid_ownership_share = (ownership_share >= 0) & (ownership_share <= 1)
        # DSSM 20320.7.C: spouses are one owner. These inputs remain each
        # spouse's individual share in the same home, not repeated couple
        # totals. Third-party owners' shares are not in the marital unit.
        marital_ownership_share = person.marital_unit.sum(ownership_share)
        valid_marital_ownership_share = (
            (person.marital_unit.sum(~valid_ownership_share) == 0)
            & (marital_ownership_share >= 0)
            & (marital_ownership_share <= 1)
        )
        valid_ownership_share = where(
            state == states.DE,
            valid_marital_ownership_share,
            valid_ownership_share,
        )
        ownership_share = where(
            state == states.DE, marital_ownership_share, ownership_share
        )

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

        def _recover_share(values):
            from fractions import Fraction

            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            out = arr64.copy()
            matched = np.zeros(arr64.shape, dtype=bool)
            for raw_val in np.unique(arr32):
                val = float(raw_val)
                if not np.isfinite(val) or val <= 0.0:
                    continue
                mask = arr32 == raw_val
                tol = float(0.5 * np.spacing(np.float32(abs(raw_val)))) * 1.01
                frac = Fraction(val).limit_denominator(1000)
                cand = frac.numerator / float(frac.denominator)
                if abs(val - cand) <= tol:
                    out = np.where(mask, cand, out)
                    matched = matched | mask
            rounded6 = np.round(arr64, 6)
            hit6 = (~matched) & (np.abs(arr64 - rounded6) <= half_ulp * 1.01)
            return np.where(hit6, rounded6, out)

        applicant_home_equity = np.maximum(
            _recover_cents(home_value) - _recover_cents(encumbrances), 0.0
        ) * _recover_share(ownership_share)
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
        exception = (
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
        ) | or_dependent_relative

        return exception | (
            valid_ownership_share
            & (
                np.round(applicant_home_equity, 6)
                <= np.round(np.asarray(home_equity_limit, dtype=np.float64), 6)
            )
        )
