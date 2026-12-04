from policyengine_us.model_api import *


class is_medicaid_ltss_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets modeled Medicaid LTSS income threshold"
    definition_period = MONTH
    documentation = (
        "Tests only the income threshold for the selected modeled Medicaid "
        "LTSS financial pathway. Gross earned and unearned income and QIT "
        "deposits determine income after trust treatment; Washington applies "
        "the represented WAC 182-513-1340 source exclusions before its "
        "special income limit and medically needy payment thresholds. "
        "Washington medically needy expenses and cost of care are trusted "
        "inputs; this variable "
        "does not validate a trust, expense, service, or facility rate. The "
        "Washington institutional branch models the WAC 182-513-1395(4) "
        "payment threshold using income only: the excess-resources term in "
        "subsection (4)(a) is unmodeled, which makes this variable slightly "
        "lenient on its own, although the composite screen still applies "
        "the resource test. The three- or six-month spenddown process in "
        "subsection (5) and the WAC 182-515-1507 categorically needy route "
        "that bypasses the special income limit are also unmodeled. The "
        "Delaware special income limit is 250% of the SSI standard and "
        "applies only to nursing facility residents (DSSM 20100.2.2); "
        "Delaware's 100%-of-SSI standard for hospital stays is unmodeled, "
        "so the institutional setting should not be used for a hospitalized "
        "Delaware applicant. Delaware computes the $20 general exclusion "
        "from non-needs-based unearned income first, carries any unused "
        "part to earnings, deducts $65 and qualifying impairment-related "
        "work expenses, then counts half the earnings remainder (DSSM "
        "20200.2(f), 20240.1, and 20240.3). There is one general and "
        "earned exclusion per couple budget. "
        "Applicants with a community spouse receive only the eligible "
        "$20 deduction (DSSM 20990). Georgia (GA DHS Medicaid Policy "
        "Manual §§ 2407 and 2510) and Mississippi (23 Miss. Admin. Code "
        "Pt. 105, R. 6.3(A)(3) and R. 7.4) apply a strict less-than test "
        "against their 300% special income limit (countable income equal "
        "to or exceeding $2,982 in 2026 requires a QIT/Income Trust). In "
        "Mississippi, a nursing-facility or ICF/IID resident with a caller-"
        "validated Income Trust (ms_medicaid_ltss_has_valid_income_trust=True "
        "per 23 Miss. Admin. Code Pt. 103, R. 5.17(A),(C)(4)) remains "
        "income-eligible even when $0 or only partial excess income is "
        "retained in the trust; acute-care long-term hospital inpatients "
        "cannot use an Income Trust under R. 5.17(B) and Pt. 105, "
        "R. 6.3(A)(2). Wyoming applies a 300% SSI special income limit "
        "($2,982 in 2026; WY EOM Table 1A, POL M1001A/M1001D) with Miller "
        "Trusts for nursing-facility residents (POL M805 #8) but not "
        "acute hospital stays. Virginia (DMAS M1460.611, M1460.710, M00 "
        "Income Charts pp. 17-18) and Pennsylvania (55 Pa. Code §§ 181.11, "
        "181.131-.132; PA LTC Handbook 468.21-.22 & 468 Appendix A) apply "
        "300% SSI SPECIAL_INCOME without Miller Trusts and route over-cap "
        "institutional applicants to SSI-related ABD Medically Needy "
        "spenddown ($20 general to non-needs-based unearned then earned, "
        "$65 + IRWE + 1/2 earned, less medical expenses and cost of care "
        "against Virginia's Group I/II/III or Pennsylvania's $425/month "
        "medically needy income limit)."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.236",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/f-6800-qualified-income-trust",
        "https://dhss.delaware.gov/wp-content/uploads/sites/11/2026/06/2026-SSI-Related-Income-Standards-and-Medicare-Premiums.pdf#page=1",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=1",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=6",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=9",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=71",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1395",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1340",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-515-1508",
        "https://www.ssa.gov/OP_Home/cfr20/416/416-1112.htm",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2510/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2407/",
        "https://www.sos.ms.gov/adminsearch/ACCode/00000524c.pdf#page=26",
        "https://sites.google.com/wyo.gov/ecom/tables/table1a",
        "https://www.dmas.virginia.gov/media/6482/m14-long-term-care.pdf",
        "https://www.dmas.virginia.gov/media/6468/m00-income-charts.pdf#page=18",
        "https://www.pacodeandbulletin.gov/Display/pacode?file=/secure/pacode/data/055/chapter181/s181.11.html&d=reduce",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        setting = person("medicaid_ltss_setting", period)
        settings = setting.possible_values
        pathway = person("medicaid_ltss_financial_pathway", period)
        pathways = pathway.possible_values
        income = person("medicaid_ltss_countable_income", period)
        # The special income limit is zero outside the modeled states and
        # assistance-unit sizes; the SPECIAL_INCOME pathway gate below is what
        # keeps an unmodeled person from passing with zero income.
        special_income_limit = person("medicaid_ltss_special_income_limit", period)

        # Recover exact cent values stored in float32 (within half-ULP) while
        # leaving sub-cent synthetic floats untouched so boundary comparisons
        # are not distorted by float32 storage noise.
        def _recover_cents(values):
            arr32 = np.asarray(values, dtype=np.float32)
            arr64 = arr32.astype(np.float64)
            rounded = np.round(arr64, 2)
            half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
            return np.where(np.abs(arr64 - rounded) <= half_ulp * 1.01, rounded, arr64)

        income_cents = _recover_cents(income)
        limit_cents = _recover_cents(special_income_limit)
        ms_valid_non_hospital_income_trust = (
            (state == states.MS)
            & ~person("medicaid_ltss_is_hospital_inpatient", period)
            & person("ms_medicaid_ltss_has_valid_income_trust", period)
        )
        special_income_eligible = (
            where(
                (state == states.GA) | (state == states.MS),
                income_cents < limit_cents,
                income_cents <= limit_cents,
            )
            | ms_valid_non_hospital_income_trust
        )

        medically_needy_expenses = person(
            "medicaid_ltss_medically_needy_expenses", period
        )
        cost_of_care = person("medicaid_ltss_cost_of_care", period)
        washington_institutional_mn_eligible = (setting == settings.INSTITUTIONAL) & (
            max_(income - medically_needy_expenses, 0) <= cost_of_care
        )
        washington_hcbs_mn_eligible = (setting == settings.HCBS) & (
            max_(
                income - medically_needy_expenses - cost_of_care,
                0,
            )
            <= p.wa.medically_needy.income_level
        )
        # Virginia (DMAS M1460.710; M00 Income Charts p. 18) and Pennsylvania
        # (55 Pa. Code §§ 181.11(c), 181.131-.132; PA LTC Handbook 468.22 &
        # 468 Appendix A) SSI-related ABD Medically Needy spenddown:
        # apply SSI disregards ($20 general to non-needs-based unearned then
        # earned, $65 + IRWE + 1/2 earned) to countable gross income (excluding
        # VA Aid & Attendance and federal excluded non-income from unearned
        # first), then compare net remaining after medical expenses and cost of
        # care against the state's monthly medically needy income limit.
        ssi_exclusions = parameters(period).gov.ssa.ssi.income.exclusions
        mn_earned = _recover_cents(
            max_(person("medicaid_ltss_qit_adjusted_earned_income", period), 0)
        )
        mn_unearned_gross = _recover_cents(
            max_(person("medicaid_ltss_qit_adjusted_unearned_income", period), 0)
        )
        mn_va_aa = _recover_cents(
            max_(person("medicaid_ltss_va_aid_and_attendance_income", period), 0)
        )
        mn_fed_non_inc = _recover_cents(
            max_(person("medicaid_ltss_excluded_non_income", period), 0)
        )
        mn_unearned = np.maximum(mn_unearned_gross - mn_va_aa - mn_fed_non_inc, 0.0)
        mn_needs_based = _recover_cents(
            max_(person("medicaid_ltss_qit_adjusted_needs_based_income", period), 0)
        )
        mn_unearned_disregard = np.minimum(
            np.maximum(mn_unearned - mn_needs_based, 0.0),
            float(ssi_exclusions.general),
        )
        mn_unused_general = np.maximum(
            float(ssi_exclusions.general) - mn_unearned_disregard, 0.0
        )
        mn_irwe = _recover_cents(
            max_(
                person(
                    "medicaid_ltss_excluded_impairment_related_work_expenses", period
                ),
                0,
            )
        )
        mn_countable_earned = np.maximum(
            mn_earned - mn_unused_general - float(ssi_exclusions.earned) - mn_irwe,
            0.0,
        ) * (1.0 - float(ssi_exclusions.earned_share))
        abd_mn_countable_income = (
            mn_unearned - mn_unearned_disregard + mn_countable_earned
        )
        branch_name = getattr(person.simulation, "branch_name", "default")
        countable_h = (
            person.get_holder("medicaid_ltss_countable_income")
            if getattr(person, "simulation", None) is not None
            else None
        )
        ind_h = (
            person.get_holder("medicaid_ltss_individual_countable_income")
            if getattr(person, "simulation", None) is not None
            else None
        )
        direct_mn_override = (
            countable_h is not None
            and period in countable_h.get_input_periods(branch_name=branch_name)
        ) or (
            ind_h is not None
            and period in ind_h.get_input_periods(branch_name=branch_name)
        )
        if direct_mn_override:
            per_person_direct = (
                (mn_earned == 0.0) & (mn_unearned_gross == 0.0) & (income_cents > 0.0)
            )
            abd_mn_countable_income = np.where(
                per_person_direct,
                np.maximum(income_cents - float(ssi_exclusions.general), 0.0),
                abd_mn_countable_income,
            )
        va_group = person.household("va_medicaid_ltss_locality_group", period)
        va_groups = va_group.possible_values
        va_mn_limit = select(
            [
                va_group == va_groups.GROUP_I,
                va_group == va_groups.GROUP_II,
                va_group == va_groups.GROUP_III,
            ],
            [
                float(p.va.medically_needy.income_level.GROUP_I),
                float(p.va.medically_needy.income_level.GROUP_II),
                float(p.va.medically_needy.income_level.GROUP_III),
            ],
            default=float(p.va.medically_needy.income_level.GROUP_I),
        )
        mn_expenses64 = _recover_cents(max_(medically_needy_expenses, 0))
        cost_of_care64 = _recover_cents(max_(cost_of_care, 0))
        abd_mn_net_after_care = np.maximum(
            abd_mn_countable_income - mn_expenses64 - cost_of_care64, 0.0
        )
        va_institutional_mn_eligible = (
            (state == states.VA)
            & (setting == settings.INSTITUTIONAL)
            & (np.round(abd_mn_net_after_care, 6) <= np.round(va_mn_limit, 6))
        )
        pa_institutional_mn_eligible = (
            (state == states.PA)
            & (setting == settings.INSTITUTIONAL)
            & (
                np.round(abd_mn_net_after_care, 6)
                <= np.round(float(p.pa.medically_needy.income_level), 6)
            )
        )

        return ((pathway == pathways.SPECIAL_INCOME) & special_income_eligible) | (
            (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
            & (
                (
                    (state == states.WA)
                    & (
                        washington_institutional_mn_eligible
                        | washington_hcbs_mn_eligible
                    )
                )
                | va_institutional_mn_eligible
                | pa_institutional_mn_eligible
            )
        )
