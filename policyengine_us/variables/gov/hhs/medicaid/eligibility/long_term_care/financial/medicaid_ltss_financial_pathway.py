from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import (
    ltss_formula_returned_none as _ltss_formula_returned_none,
)


class MedicaidLTSSFinancialPathway(Enum):
    SPECIAL_INCOME = "Special income"
    INSTITUTIONAL_MEDICALLY_NEEDY = "Institutional medically needy"
    UNMODELED = "Unmodeled"


class medicaid_ltss_financial_pathway(Variable):
    value_type = Enum
    possible_values = MedicaidLTSSFinancialPathway
    default_value = MedicaidLTSSFinancialPathway.UNMODELED
    entity = Person
    label = "Medicaid LTSS financial pathway"
    definition_period = MONTH
    documentation = (
        "Identifies the modeled financial pathway for the opt-in Medicaid "
        "long-term services and supports threshold screen. Except in Ohio, "
        "modeled routes are SSI-related, so a person who is not aged, blind, "
        "or disabled is unmodeled (42 CFR 435.236; 42 CFR 435.1005); Ohio's "
        "special income level pathway covers institutional applicants "
        "regardless of age, blindness, or disability status when excess "
        "income prevents base Medicaid eligibility (Ohio Admin. Code "
        "5160:1-6-03 and 5160:1-6-03.1(B); approved Ohio SPA OH-24-0013, "
        "page 51; this screen does not test base Medicaid eligibility and "
        "routes qualifying Ohio institutional applicants directly through "
        "the special-income threshold). "
        "Institutional pathways are modeled for Texas, Delaware, Washington, "
        "New Jersey, Florida, Colorado, Ohio, Oregon, Alabama, Georgia, "
        "Indiana, and Idaho. New Jersey, Florida, Colorado, Ohio, Oregon, "
        "Alabama, Georgia, Indiana, and Idaho evaluate institutionalized "
        "applicants under individual budgets (assistance unit size 1) "
        "through the 300% special income limit (N.J.A.C. 10:71-5.6(c)5 "
        "Table B Row V; Fla. Admin. Code Ann. R. 65A-1.713(1)(d) and "
        "65A-1.716(5)(b); 10 CCR 2505-10 § 8.100.7.A and 8.100.7.C.2.a; "
        "Ohio Admin. Code 5160:1-6-03.1(B); OAR 461-155-0250(2), "
        "461-135-0745, and 461-135-0750; Ala. Admin. Code r. "
        "560-X-25-.10(1) and .11(2); GA DHS Medicaid Policy Manual §§ 2141 "
        "and 2510; 405 IAC 2-1.1-5(g) and 2-1-1(6); IDAPA 16.03.05.720). "
        "Ohio, Oregon, Alabama, and Indiana cover both "
        "nursing-facility and hospital stays of at least 30 consecutive "
        "days (Ohio Admin. Code 5160:1-6-01.1(A)(4), (20); OAR "
        "461-135-0745; Ala. Admin. Code r. 560-X-25-.11(2); 405 IAC "
        "2-1-1(6)). Georgia's modeled institutional pathway covers "
        "nursing-facility and institutionalized-hospice stays (GA DHS "
        "§§ 2141 and 2510): acute-only Hospital COA (§ 2137) is exempt "
        "from the LTSS home-equity bar under § 2316 and is unmodeled "
        "(hospital inpatient stays fail closed), post-admission Georgia "
        "same-facility couples (§ 2510) are evaluated individually first "
        "and fail closed only when at least one spouse reaches or exceeds "
        "the 300% special income limit while flagged via "
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility, "
        "and Georgia admission-month dual-institutional couples (§§ 2502, "
        "2503, and 2510, where a $3,000 combined couple resource limit "
        "applies in both same-facility and separate-facility placements "
        "during the admission month) fail closed when flagged via "
        "ga_medicaid_ltss_is_month_of_admission or "
        "medicaid_ltss_is_month_of_institutional_admission (both reset each "
        "month). "
        "Idaho restricts the 300% long-term care pathway to nursing "
        "facilities and ICF/IIDs, so active hospital-only inpatient stays "
        "fail closed (IDAPA 16.03.05.720); under federal 42 CFR 435.622(c) "
        "and CMS MACPro IG p. 2 (overriding IDAPA 16.03.05.735.03; see "
        "us-id:medicaid-ltss-hospital-to-nf-30-day-period), continuous "
        "hospital days immediately preceding a nursing-facility transfer "
        "count toward the 30-day stay, so callers who have transitioned to "
        "a nursing facility leave medicaid_ltss_is_hospital_inpatient "
        "false; Idaho's PAARR disability "
        "deeming for skilled-nursing residents (§ 720.05) and 6-month "
        "same-room couple election (§ 720.01) are unmodeled (assistance "
        "unit size 2 fails closed). Arizona qualifying ALTCS institutional "
        "residents under A.R.S. § 36-2934(A)(4), A.A.C. R9-28-406(A)(1) "
        "(NF, age-limited IMD under 21, age 21 for individuals who were "
        "receiving qualifying inpatient psychiatric services immediately before "
        "turning 21 and continue to require them — ending when those services "
        "are no longer required or at age 22, whichever is earlier, under "
        "42 U.S.C. § 1396d(h)(1)(C), requiring BOTH "
        "medicaid_ltss_is_temporary_hospitalization_from_imd=True and "
        "az_medicaid_ltss_imd_continuing_from_before_age_21=True during "
        "temporary acute hospitalization — or age 65+, ICF/IID, qualifying "
        "hospice, or qualifying LTC bed in a hospital where "
        "medicaid_ltss_is_hospital_inpatient is false; acute-care-only "
        "hospital stays use the pre-admission setting under AHCCCS EPM "
        "MA521.C and fail closed when medicaid_ltss_is_hospital_inpatient "
        "is true, and refused-HCBS 100%-net living arrangements in "
        "R9-28-406(B) are outside the modeled setting), and CMS § 1115 "
        "expenditure authorities 7(b) and 10 (permitting qualifying "
        "non-ABD under-65 PAS-eligible applicants without requiring "
        "is_ssi_aged_blind_disabled), Tennessee aged, blind, or disabled "
        "Institutional Medicaid residents under Tenn. Comp. R. & Regs. "
        "1200-13-20-.08(5)(c) and (e) (non-ABD child/pregnant hospital "
        "pathways are unmodeled; short-stay hospice and early-death "
        "exceptions are caller-resolved; acute-care-only Institutional "
        "Medicaid Hospital—when medicaid_ltss_is_hospital_inpatient=True and "
        "both medicaid_ltss_is_temporary_hospitalization_from_nursing_facility "
        "and medicaid_ltss_is_temporary_hospitalization_from_icf_iid are "
        "False—provides no LTSS so it disallows QITs and is exempt from the "
        "42 USC 1396p(f) home-equity bar, whereas temporary hospitalizations "
        "from a nursing facility or ICF/IID retain QIT eligibility and the "
        "home-equity bar), New Mexico "
        "aged, blind, or disabled Institutional Care Medicaid residents "
        "under N.M. Admin. Code §§ 8.281.400.10, 8.281.500.17, and "
        "8.281.500.18 (nursing facility, ICF/IID, and acute-care hospital "
        ">= 30 days, with acute-care-only hospital inpatients exempt from the "
        "42 USC 1396p(f)(1)(A) LTSS home-equity bar only when "
        "medicaid_ltss_is_hospital_inpatient=True and both "
        "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility and "
        "medicaid_ltss_is_temporary_hospitalization_from_icf_iid are False; "
        "temporary hospitalizations from a nursing facility under 8.312.2.16 "
        "NMAC or an ICF/IID under 8.313.2.20 NMAC remain subject to the "
        "$752,000 home-equity bar; lower 100% "
        "SSI-FBR route for stays under 30 days is unmodeled, and "
        "entry-month parental income and resource deeming for blind or "
        "disabled minors under age 18 entering an institution from a "
        "parental household under N.M. Admin. Code §§ 8.281.500.16 and "
        ".20 is outside modeled scope—callers must use this screen only "
        "for adults or for minors not subject to entry-month parental "
        "deeming (minors not entering from a parental household, or "
        "minors after the initial month of institutional entry)), South "
        "Dakota aged, blind, or disabled institutional residents (S.D. "
        "Admin. R. 67:46:03:03 and 67:46:04:14: licensed hospital, "
        "nursing facility, or ICF/IID >= 30 consecutive days; assisted "
        "living and adult foster care without HCBS are outside "
        "institutional scope; same-month dual-institutional couples with "
        "a $3,000 combined limit under S.D. Admin. R. 67:46:05:30 and "
        "67:46:05:42(8) fail closed when flagged via "
        "sd_medicaid_ltss_spouses_begin_services_in_same_month), Alaska "
        "aged, blind, or disabled medical-institution residents (Alaska "
        "Stat. § 47.07.020(b)(6); 7 AAC 100.500(2) and 100.502(b): >= 30 "
        "consecutive days requiring SNF/ICF/ICF-IID level of care), and "
        "Mississippi aged, blind, or disabled institutional residents "
        "(23 Miss. Admin. Code Pt. 105, R. 6.3(A)-(B) and R. 7.4: nursing "
        "facility, ICF/IID, or long-term hospitalization >= 30 consecutive "
        "days) route to SPECIAL_INCOME for individual budgets. For New "
        "Jersey and Colorado, "
        "setting models nursing-facility residents only: acute general and "
        "Class A special hospitals excluded from New Jersey's cap under "
        "N.J.A.C. 10:71-3.14 and hospital stays outside Colorado's over-cap "
        "Income Trust route under 10 CCR 2505-10 § 8.100.7.A are unmodeled, "
        "so the institutional setting should not be used for hospitalized "
        "applicants in those states. New Jersey spouses in the same "
        "institution (N.J.A.C. 10:71-5.4(b)(2)(ii)) are also unmodeled and "
        "fail closed when flagged via "
        "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility. "
        "HCBS pathways are modeled only for Washington's "
        "source-named COPES, New Freedom, and Residential Support waivers; "
        "their enabled flags exist for reform analysis, so the disabled "
        "branch is reform-only-reachable. All other states, settings, "
        "waivers, and unsupported assistance-unit sizes are unmodeled. "
        "Aged, blind, or disabled status is an annual input, so it cannot "
        "change within a year on this monthly screen. The setting input is "
        "independent of is_in_medicaid_facility; populating only that "
        "variable leaves the setting UNKNOWN and the pathway unmodeled. "
        "Washington applies represented WAC 182-513-1340 source "
        "exclusions before comparing income with its special income "
        "limit, as required by WAC 182-513-1317(2)."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.236",
        "https://www.law.cornell.edu/cfr/text/42/435.1005",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=1",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1317",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1505",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-5-6",
        "https://www.nj.gov/humanservices/notices/documents/rules-and-regulations/NJAC%2010_71%20%20MEDICAID%20ONLY.PDF#page=240",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-713",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-03.1",
        "https://www.medicaid.gov/medicaid/spa/downloads/OH-24-0013.pdf#page=51",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=313642",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-155-0250",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.10",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2141/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2510/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1.1-5",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-1-1",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=47",
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R9-28-406",
        "https://www.medicaid.gov/sites/default/files/2022-10/az-hccc-ca-10142022.pdf#page=22",
        "https://www.law.cornell.edu/regulations/tennessee/Tenn-Comp-R-Regs-1200-13-20-.08",
        "https://www.srca.nm.gov/parts/title08/08.281.0500.html",
        "https://sdlegislature.gov/Rules/Administrative/67:46:04:14",
        "https://sdlegislature.gov/Rules/Administrative/67:46:03:03",
        "https://www.akleg.gov/basis/statutes.asp?media=print&secStart=47.07.020&secEnd=47.07.020",
        "https://www.law.cornell.edu/regulations/alaska/7-AAC-100.502",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=26",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        setting = person("medicaid_ltss_setting", period)
        settings = setting.possible_values
        waiver = person("medicaid_ltss_waiver", period)
        waivers = waiver.possible_values
        assistance_unit_size = person("medicaid_ltss_assistance_unit_size", period)
        income = person("medicaid_ltss_individual_countable_income", period)
        special_income_limit = person("medicaid_ltss_special_income_limit", period)
        aged_blind_disabled = person("is_ssi_aged_blind_disabled", period.this_year)

        institutional = (setting == settings.INSTITUTIONAL) & (waiver == waivers.NONE)
        washington_hcbs = (setting == settings.HCBS) & (
            ((waiver == waivers.WA_COPES) & p.wa.waivers.copes.enabled)
            | ((waiver == waivers.WA_NEW_FREEDOM) & p.wa.waivers.new_freedom.enabled)
            | ((waiver == waivers.WA_RSW) & p.wa.waivers.rsw.enabled)
        )

        texas_or_delaware_institutional = (
            institutional
            & aged_blind_disabled
            & ((state == states.TX) | (state == states.DE))
            & ((assistance_unit_size == 1) | (assistance_unit_size == 2))
        )
        branch_name = getattr(person.simulation, "branch_name", "default")
        # Preserve Batch 2 carry-forward on medicaid_ltss_is_hospital_inpatient
        # for NJ/CO while scoping it to the input month for Batch 3 (GA/IN/ID).
        raw_hospital = person("medicaid_ltss_is_hospital_inpatient", period)
        hosp_holder = (
            person.get_holder("medicaid_ltss_is_hospital_inpatient")
            if getattr(person, "simulation", None) is not None
            else None
        )
        hosp_input_periods = (
            hosp_holder.get_input_periods(branch_name=branch_name)
            if hosp_holder is not None
            else ()
        )
        hosp_var = (
            person.simulation.tax_benefit_system.variables.get(
                "medicaid_ltss_is_hospital_inpatient"
            )
            if getattr(person, "simulation", None) is not None
            else None
        )
        hosp_has_formula = hosp_var is not None and (
            (
                hosp_var.get_formula(period) is not None
                and not _ltss_formula_returned_none(
                    getattr(person, "simulation", None), hosp_holder, period
                )
            )
            or (
                hosp_var.get_formula(period) is None
                and (
                    bool(getattr(hosp_var, "adds", None))
                    or bool(getattr(hosp_var, "subtracts", None))
                )
            )
        )
        hosp_has_period_input = (
            hosp_has_formula
            or period in hosp_input_periods
            or period.this_year in hosp_input_periods
        )
        batch3_4_state = (
            (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
            | (state == states.AZ)
            | (state == states.TN)
            | (state == states.NM)
        )
        effective_hospital = (
            raw_hospital
            if hosp_has_period_input
            else where(batch3_4_state, False, raw_hospital)
        )

        # Preserve exact float64 individual countable income for sub-cent
        # cap comparisons (GA same-facility couple cap and WA special-income
        # vs medically-needy routing) when medicaid_ltss_individual_countable_income
        # is unmodified and has no direct input.
        def _recover_cents_sil(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
            )

        income_exact64 = _recover_cents_sil(income)
        sil_exact64 = _recover_cents_sil(special_income_limit)
        sim = getattr(person, "simulation", None)
        branch_name = getattr(sim, "branch_name", "default")
        if sim is not None and np.any((state == states.GA) | (state == states.WA)):
            from policyengine_us.system import system as _baseline_system

            def _unmodified_no_direct_input(vname):
                h = person.get_holder(vname)
                if h is not None and period in h.get_input_periods(
                    branch_name=branch_name
                ):
                    return False
                v_obj = sim.tax_benefit_system.variables.get(vname)
                b_obj = _baseline_system.variables.get(vname)
                if v_obj is None or b_obj is None:
                    return False
                if getattr(v_obj, "is_neutralized", False) or getattr(
                    v_obj, "is_deleted", False
                ):
                    return False
                try:
                    ab = parameters(period).gov.abolitions
                    if vname in ab and bool(ab[vname]):
                        return False
                except Exception:
                    pass
                v_end = getattr(v_obj, "end", None)
                b_end = getattr(b_obj, "end", None)
                if v_end != b_end:
                    p_start = str(period.start)
                    if (v_end is not None and str(v_end) < p_start) != (
                        b_end is not None and str(b_end) < p_start
                    ):
                        return False
                if (
                    getattr(v_obj, "defined_for", None)
                    != getattr(b_obj, "defined_for", None)
                    or getattr(v_obj, "default_value", None)
                    != getattr(b_obj, "default_value", None)
                    or getattr(v_obj, "adds", None) != getattr(b_obj, "adds", None)
                    or getattr(v_obj, "subtracts", None)
                    != getattr(b_obj, "subtracts", None)
                ):
                    return False
                vf = v_obj.get_formula(period)
                bf = b_obj.get_formula(period)
                return vf is bf or (
                    vf is not None
                    and bf is not None
                    and getattr(vf, "__code__", None) == getattr(bf, "__code__", None)
                )

            if _unmodified_no_direct_input("medicaid_ltss_individual_countable_income"):
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_individual_countable_income import (
                    _compute_individual_income_and_id_non_fsi_cp,
                )

                income_exact64, _ = _compute_individual_income_and_id_non_fsi_cp(
                    person, period, parameters
                )
        # Georgia PAMMS §§ 2502, 2503, 2510: during the admission month,
        # dual-institutional couples use an unmodeled $3,000 couple resource
        # limit and fail closed; after admission, individual $2,000 resource
        # and strict < 300% income caps apply first, so same-facility couples
        # only fail closed when at least one spouse fails the individual
        # income cap (invoking the unmodeled same-facility couple income cap).
        ga_ind_cap64 = round(
            float(p.ga.special_income_limit.rate)
            * float(parameters(period).gov.ssa.ssi.amount.individual),
            2,
        )
        ga_spouse_cap64 = where(sil_exact64 > 0.0, sil_exact64, ga_ind_cap64)
        ga_same_facility_needs_couple_cap = (
            (state == states.GA)
            & person.marital_unit(
                "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
                period,
            )
            & person.marital_unit.any(
                np.round(income_exact64, 9) >= np.round(ga_spouse_cap64, 9)
            )
        )
        person_admission_month = person(
            "medicaid_ltss_is_month_of_institutional_admission", period
        )
        same_facility_unmodeled_couple = (person.marital_unit.nb_persons() == 2) & (
            (
                (state == states.NJ)
                & person.marital_unit(
                    "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
                    period,
                )
            )
            | (
                (state == states.GA)
                & (
                    person.marital_unit(
                        "ga_medicaid_ltss_is_month_of_admission",
                        period,
                    )
                    | person.marital_unit.all(person_admission_month)
                    | ga_same_facility_needs_couple_cap
                )
            )
        )
        # GA PAMMS § 2502 and IN Medicaid PM § 2635.10.00 (pp. 66-67):
        # parental resource deeming applies during the actual admission month
        # only when an unmarried child lived with a qualifying co-resident
        # ineligible parent (medicaid_ltss_has_deemable_parent_in_admission_month),
        # and ends in the month following admission (even if the child's first
        # application is delayed to a post-admission month). Under IN PM
        # § 2635.10.00 p. 66, parental resources are considered through the
        # month the child turns 18 unless the child turns 18 on the first day
        # of the month (social_security_birth_day == 1); under p. 67, parental
        # resources are exempt beginning in the month of birth if an infant
        # remains institutionalized/hospitalized in the following month.
        _raw_monthly_age = person("monthly_age", period)
        _annual_age = person("age", period.this_year)
        _sim_ma = getattr(person, "simulation", None)
        _ma_h = person.get_holder("monthly_age") if _sim_ma is not None else None
        _ma_bn = getattr(_sim_ma, "branch_name", "default")
        _ma_has_in = _ma_h is not None and bool(
            _ma_h.get_input_periods(branch_name=_ma_bn)
        )
        if _ma_has_in:
            from policyengine_us.tools.ltss_inputs import (
                ltss_monthly_age_explicit_mask,
            )

            _ma_row_exp = ltss_monthly_age_explicit_mask(_sim_ma, _ma_h, period)
            if _ma_row_exp is not None and _ma_row_exp.shape == _raw_monthly_age.shape:
                monthly_age = where(_ma_row_exp, _raw_monthly_age, _annual_age)
            else:
                _age_h = person.get_holder("age")
                _by_h = person.get_holder("birth_year")
                _has_explicit_annual = (
                    _age_h is not None
                    and bool(_age_h.get_input_periods(branch_name=_ma_bn))
                ) or (
                    _by_h is not None
                    and bool(_by_h.get_input_periods(branch_name=_ma_bn))
                )
                monthly_age = (
                    where(
                        (_raw_monthly_age == 0) & (_annual_age > 0),
                        _annual_age,
                        _raw_monthly_age,
                    )
                    if _has_explicit_annual
                    else _raw_monthly_age
                )
        else:
            monthly_age = _raw_monthly_age
        in_birth_month_exempt = (
            (state == states.IN)
            & (monthly_age == 0)
            & person(
                "in_medicaid_ltss_is_institutionalized_from_birth_through_following_month",
                period,
            )
        )
        has_deemable_parent_in_admission = person(
            "medicaid_ltss_has_deemable_parent_in_admission_month", period
        )
        birth_month = person("social_security_birth_month", period.this_year)
        birth_day = person("social_security_birth_day", period.this_year)
        cur_month = period.start.month
        in_turning_18_deemable = (monthly_age == 18) & (
            ((birth_month > 0) & (birth_month > cur_month))
            | (((birth_month == 0) | (birth_month == cur_month)) & (birth_day != 1))
        )
        ga_in_minor_deemable_age = (
            (state == states.GA)
            & ((monthly_age < 18) | ((monthly_age == 18) & (birth_month > cur_month)))
        ) | ((state == states.IN) & ((monthly_age < 18) | in_turning_18_deemable))
        ga_in_unmodeled_admission_month_minor = (
            ga_in_minor_deemable_age
            & (person.marital_unit.nb_persons() == 1)
            & has_deemable_parent_in_admission
            & (~in_birth_month_exempt)
        )
        # AHCCCS MA521.C: Arizona evaluates a hospitalized applicant using the
        # living arrangement immediately before hospital admission — anyone
        # transferring from a qualifying nursing facility, ICF/IID, qualifying
        # hospital LTC bed, qualifying hospice, or age-eligible IMD (under 21,
        # age 21 for individuals who were receiving qualifying inpatient
        # psychiatric services immediately before turning 21 and continue to
        # require them up to age 22, with BOTH
        # medicaid_ltss_is_temporary_hospitalization_from_imd and
        # az_medicaid_ltss_imd_continuing_from_before_age_21 set to True per
        # 42 U.S.C. § 1396d(h)(1)(C), or 65+ per 42 U.S.C. § 1396d(a)(B) and
        # A.A.C. R9-28-406) retains LTSS institutional setting (SPECIAL_INCOME),
        # while acute-only hospital admissions (and non-continuing 21-64 IMD
        # transfers) remain unmodeled.
        is_temp_hosp_from_ltss_facility = person(
            "medicaid_ltss_is_temporary_hospitalization_from_nursing_facility",
            period,
        ) | person(
            "medicaid_ltss_is_temporary_hospitalization_from_icf_iid",
            period,
        )
        person_age = monthly_age
        az_temp_hosp_from_qualifying_ltss_setting = (
            is_temp_hosp_from_ltss_facility
            | person(
                "medicaid_ltss_is_temporary_hospitalization_from_hospital_ltc_bed",
                period,
            )
            | person("medicaid_ltss_is_temporary_hospitalization_from_hospice", period)
            | (
                person("medicaid_ltss_is_temporary_hospitalization_from_imd", period)
                & (
                    (person_age < 21)
                    | (
                        (person_age < 22)
                        & person(
                            "az_medicaid_ltss_imd_continuing_from_before_age_21",
                            period,
                        )
                    )
                    | (person_age >= 65)
                )
            )
        )
        sd_same_month_unmodeled_couple = (
            (state == states.SD)
            & (person.marital_unit.nb_persons() == 2)
            & person.marital_unit(
                "sd_medicaid_ltss_spouses_begin_services_in_same_month",
                period,
            )
        )
        # ARSD 67:46:04:10(2)-(3), ARSD 67:46:05:42(2)-(3), and South Dakota
        # Medicaid State Plan Attachment 2.6-A p. 21: South Dakota deems
        # parental/stepparental income and resources in the calendar month of
        # institutional entry for unmarried children under age 21 (including
        # disabled children ages 18-20) unless born in a hospital and
        # continuously hospitalized for 30+ consecutive days from birth. Fail
        # closed for unmodeled entry-month child cases; model post-entry
        # continuing months, delayed first applications in later months, and
        # qualifying newborns individually.
        sd_unmodeled_entry_month_minor = (
            (state == states.SD)
            & (person("monthly_age", period) < 21)
            & (person.marital_unit.nb_persons() == 1)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("sd_medicaid_ltss_is_month_of_institutional_entry", period)
            & ~person(
                "sd_medicaid_ltss_child_continuously_hospitalized_from_birth",
                period,
            )
        )
        unmodeled_hospital_inpatient = (
            ((state == states.NJ) | (state == states.GA) | (state == states.ID))
            & effective_hospital
        ) | (
            (state == states.AZ)
            & (~az_temp_hosp_from_qualifying_ltss_setting)
            & effective_hospital
        )
        # IDAPA 16.03.05.762: for a non-FSI married couple (no community
        # spouse) where either spouse receives SSI/AABD cash or has an
        # approved SSI/AABD application, income and resources are mutually
        # available in the separation month (unmodeled couple SSI budget);
        # fail closed for entry-month cases and model post-separation
        # continuing months individually without CP splitting.
        id_aabd_holder = (
            person.get_holder("id_aabd")
            if getattr(person, "simulation", None) is not None
            else None
        )
        id_aabd_input_periods = (
            id_aabd_holder.get_input_periods(branch_name=branch_name)
            if id_aabd_holder is not None
            else ()
        )
        id_aabd_has_input = (
            period in id_aabd_input_periods or period.this_year in id_aabd_input_periods
        )
        if np.any(state == states.ID):
            try:
                id_aabd_value = person("id_aabd", period)
            except AttributeError:
                id_aabd_value = np.zeros_like(income)
                _sh = getattr(person.simulation, "_store_history", None)
                if _sh is not None:
                    from policyengine_core.data_storage.store_history import (
                        next_sequence_number,
                    )

                    _sh.record_store("id_aabd", period, next_sequence_number())
        else:
            id_aabd_value = np.zeros_like(income)
        id_aabd_explicit = (id_aabd_value > 0) if id_aabd_has_input else False
        receives_ssi_holder = (
            person.get_holder("receives_ssi")
            if getattr(person, "simulation", None) is not None
            else None
        )
        receives_ssi_input_periods = (
            receives_ssi_holder.get_input_periods(branch_name=branch_name)
            if receives_ssi_holder is not None
            else ()
        )
        receives_ssi_has_period_input = (
            period in receives_ssi_input_periods
            or period.this_year in receives_ssi_input_periods
        )
        if np.any(state == states.ID):
            try:
                id_receives_ssi_value = person("receives_ssi", period)
            except AttributeError:
                id_receives_ssi_value = np.zeros_like(income, dtype=bool)
                _sh = getattr(person.simulation, "_store_history", None)
                if _sh is not None:
                    from policyengine_core.data_storage.store_history import (
                        next_sequence_number,
                    )

                    _sh.record_store("receives_ssi", period, next_sequence_number())
        else:
            id_receives_ssi_value = np.zeros_like(income, dtype=bool)
        receives_ssi_reformed = False
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.system import system as _baseline_system

            var_obj = person.simulation.tax_benefit_system.variables.get("receives_ssi")
            base_obj = _baseline_system.variables.get("receives_ssi")
            if var_obj is None or base_obj is None:
                receives_ssi_reformed = True
            else:
                var_fn = var_obj.get_formula(period)
                base_fn = base_obj.get_formula(period)
                receives_ssi_reformed = var_fn is not base_fn and (
                    var_fn is None
                    or base_fn is None
                    or getattr(var_fn, "__code__", None)
                    != getattr(base_fn, "__code__", None)
                )
        id_receives_ssi = (
            id_receives_ssi_value
            if (receives_ssi_has_period_input or receives_ssi_reformed)
            else False
        )
        id_non_fsi_ssi_mandatory = person.marital_unit.any(
            (person("medicaid_ltss_ssi_income", period) > 0)
            | id_receives_ssi
            | id_aabd_explicit
            | person(
                "id_medicaid_ltss_receives_aabd_cash_or_approved_ssi_aabd",
                period,
            )
        )
        id_explicit_cp = person.marital_unit(
            "id_medicaid_ltss_elects_community_property_method", period
        )
        # IDAPA Table 733 & §§ 761-767: in the separation month of an initial
        # application for two institutionalized spouses (no community spouse),
        # IDAPA requires a $3,000 couple resource budget even when community-
        # property income budgeting is elected, so all separation-month non-FSI
        # two-spouse couples fail closed as UNMODELED.
        id_unmodeled_separation_month_couple = (
            (state == states.ID)
            & ~person("medicaid_ltss_has_community_spouse", period)
            & (person.marital_unit.nb_persons() == 2)
            & person("medicaid_ltss_is_initial_eligibility_determination", period)
            & person("id_medicaid_ltss_applying_in_separation_month", period)
        )
        individual_income_cap_institutional = (
            institutional
            & (
                (
                    aged_blind_disabled
                    & (
                        (state == states.NJ)
                        | (state == states.FL)
                        | (state == states.CO)
                        | (state == states.OR)
                        | (state == states.AL)
                        | (state == states.GA)
                        | (state == states.IN)
                        | (state == states.ID)
                        | (state == states.TN)
                        | (state == states.NM)
                        | (state == states.SD)
                        | (state == states.AK)
                        | (state == states.MS)
                    )
                )
                | (state == states.OH)
                | (state == states.AZ)
            )
            & ~same_facility_unmodeled_couple
            & ~ga_in_unmodeled_admission_month_minor
            & ~sd_same_month_unmodeled_couple
            & ~sd_unmodeled_entry_month_minor
            & ~unmodeled_hospital_inpatient
            & ~id_unmodeled_separation_month_couple
            & (assistance_unit_size == 1)
        )
        washington_modeled_setting = (
            (state == states.WA)
            & aged_blind_disabled
            & (institutional | washington_hcbs)
            & (assistance_unit_size == 1)
        )
        washington_special_income = washington_modeled_setting & (
            np.round(income_exact64, 9) <= np.round(sil_exact64, 9)
        )
        washington_medically_needy = washington_modeled_setting & (
            np.round(income_exact64, 9) > np.round(sil_exact64, 9)
        )

        return select(
            [
                texas_or_delaware_institutional,
                individual_income_cap_institutional,
                washington_special_income,
                washington_medically_needy,
            ],
            [
                MedicaidLTSSFinancialPathway.SPECIAL_INCOME,
                MedicaidLTSSFinancialPathway.SPECIAL_INCOME,
                MedicaidLTSSFinancialPathway.SPECIAL_INCOME,
                MedicaidLTSSFinancialPathway.INSTITUTIONAL_MEDICALLY_NEEDY,
            ],
            default=MedicaidLTSSFinancialPathway.UNMODELED,
        )
