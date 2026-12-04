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
        "$65 + IRWE + 1/2 earned, excluding state/local needs-based "
        "assistance per 20 CFR § 416.1124(c)(2), less medical expenses and "
        "cost of care against Virginia's Group I/II/III monthly limits or "
        "Pennsylvania's codified $2,450 six-month MNO limit ($408.33/month "
        "over a 1-6 month prospective or retroactive+prospective budget "
        "period under 55 Pa. Code § 181.14 and Chapter 181 Appendix F))."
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
        ci_override = person("medicaid_ltss_countable_income_override", period)
        ci_override_res = person(
            "medicaid_ltss_countable_income_precision_residual", period
        )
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
            return np.where(
                (half_ulp < 0.005) & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                rounded,
                arr64,
            )

        def _with_residual64(values, residual):
            val64 = np.asarray(values, dtype=np.float32).astype(np.float64)
            res64 = np.asarray(residual, dtype=np.float32).astype(np.float64)
            return np.where(res64 != 0.0, val64 + res64, _recover_cents(values))

        income_cents = np.where(
            ci_override >= 0,
            _with_residual64(ci_override, ci_override_res),
            _recover_cents(income),
        )
        limit_cents = _recover_cents(special_income_limit)
        ms_valid_non_hospital_income_trust = (
            (state == states.MS)
            & ~person("medicaid_ltss_is_hospital_inpatient", period)
            & person("ms_medicaid_ltss_has_valid_income_trust", period)
        )
        special_income_eligible = (
            where(
                (state == states.GA) | (state == states.MS) | (state == states.WY),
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
        # Virginia (DMAS M1460.611, M1460.710; M00 Income Charts p. 20) and
        # Pennsylvania (62 P.S. § 442.1; 42 C.F.R. § 435.831(a)(1), (b)(2);
        # 55 Pa. Code §§ 181.1(b), 181.11(c), 181.14, 181.131-.132; Approved PA
        # State Plan Attachment 2.6-A p. 44; PA LTC Handbook 468.22 & 468
        # Appendix A) SSI-related ABD Medically Needy spenddown:
        # - Apply SSI disregards (student earned income exclusion under 20 CFR
        #   § 416.1112(c)(3) in VA, $20 general to eligible unearned then
        #   earned, $65 + IRWE + 1/2 earned) to countable gross income
        #   (excluding VA Aid & Attendance, federal excluded non-income, and
        #   wholly state/local needs-based assistance per 20 CFR § 416.1124(c)(2)
        #   in both VA and PA).
        # - VA tests each monthly budget against the applicant's locality-group
        #   monthly limit (DMAS M1460.410, M1460.710).
        # - PA tests the mandatory six-month spenddown period (or a shortened
        #   period only when pa_medicaid_ltss_mno_shortened_budget_permitted is
        #   True, e.g., death during the budget period per 62 P.S. § 442.1(c) &
        #   55 Pa. Code § 181.1(b)) against the sum of monthly MNO limits
        #   ($2,450 for 6 months in 2026 under PA State Plan Attachment 2.6-A).
        branch_name = getattr(person.simulation, "branch_name", "default")

        def _abd_mn_month_balance(target_period):
            ssi_ex = parameters(target_period).gov.ssa.ssi.income.exclusions
            st_t = person.household("state_code", target_period)
            st_vals = st_t.possible_values
            dir_e = person("medicaid_ltss_gross_earned_income_override", target_period)
            dir_e_res = person(
                "medicaid_ltss_gross_earned_income_override_precision_residual",
                target_period,
            )
            dir_u = person(
                "medicaid_ltss_gross_unearned_income_override", target_period
            )
            dir_u_res = person(
                "medicaid_ltss_gross_unearned_income_override_precision_residual",
                target_period,
            )
            rep_e_res = person(
                "medicaid_ltss_reported_gross_earned_income_precision_residual",
                target_period,
            )
            rep_u_res = person(
                "medicaid_ltss_reported_gross_unearned_income_precision_residual",
                target_period,
            )
            ge_h = (
                person.get_holder("medicaid_ltss_gross_earned_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            gu_h = (
                person.get_holder("medicaid_ltss_gross_unearned_income")
                if getattr(person, "simulation", None) is not None
                else None
            )
            has_direct_e = (dir_e >= 0) | (
                ge_h is not None
                and target_period in ge_h.get_input_periods(branch_name=branch_name)
            )
            has_direct_u = (dir_u >= 0) | (
                gu_h is not None
                and target_period in gu_h.get_input_periods(branch_name=branch_name)
            )
            eff_e_res = np.where(has_direct_e, dir_e_res, rep_e_res)
            eff_u_res = np.where(has_direct_u, dir_u_res, rep_u_res)
            qit_e = person("medicaid_ltss_qit_adjusted_earned_income", target_period)
            qit_u = person("medicaid_ltss_qit_adjusted_unearned_income", target_period)
            # In VA and PA (no QIT), preserve float64 precision from reported or
            # directly supplied gross inputs above $131,072.
            mn_earned = np.where(
                ((st_t == st_vals.VA) | (st_t == st_vals.PA)) & (eff_e_res != 0),
                np.maximum(_with_residual64(qit_e, eff_e_res), 0.0),
                _recover_cents(max_(qit_e, 0)),
            )
            mn_unearned_gross = np.where(
                ((st_t == st_vals.VA) | (st_t == st_vals.PA)) & (eff_u_res != 0),
                np.maximum(_with_residual64(qit_u, eff_u_res), 0.0),
                _recover_cents(max_(qit_u, 0)),
            )
            mn_va_aa = _recover_cents(
                max_(
                    person("medicaid_ltss_va_aid_and_attendance_income", target_period),
                    0,
                )
            )
            mn_fed_non_inc = _recover_cents(
                max_(person("medicaid_ltss_excluded_non_income", target_period), 0)
            )
            mn_unearned_base = np.maximum(
                mn_unearned_gross - mn_va_aa - mn_fed_non_inc, 0.0
            )
            mn_state_local_nb = np.minimum(
                _recover_cents(
                    max_(
                        person(
                            "medicaid_ltss_state_local_needs_based_assistance",
                            target_period,
                        ),
                        0,
                    )
                ),
                mn_unearned_base,
            )
            # VA (DMAS M1460.611) and PA (approved State Plan Attachment 2.6-A
            # p. 44; 42 CFR § 435.831(b)(2); 20 CFR § 416.1124(c)(2)) both use
            # SSI methodology for ABD medically needy and therefore exclude
            # wholly state/local needs-based assistance from countable unearned
            # income (and remove it from the $20 general disregard bar).
            mn_unearned = np.where(
                (st_t == st_vals.VA) | (st_t == st_vals.PA),
                np.maximum(mn_unearned_base - mn_state_local_nb, 0.0),
                mn_unearned_base,
            )
            mn_needs_based_raw = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_qit_adjusted_needs_based_income", target_period
                    ),
                    0,
                )
            )
            mn_needs_based_bar = np.where(
                (st_t == st_vals.VA) | (st_t == st_vals.PA),
                np.maximum(mn_needs_based_raw - mn_state_local_nb, 0.0),
                mn_needs_based_raw,
            )
            mn_unearned_disregard = np.minimum(
                np.maximum(mn_unearned - mn_needs_based_bar, 0.0),
                float(ssi_ex.general),
            )
            mn_unused_general = np.maximum(
                float(ssi_ex.general) - mn_unearned_disregard, 0.0
            )
            # Virginia DMAS M1460.611 & 20 C.F.R. § 416.1112(c)(3): apply the
            # SSI student earned income exclusion consecutively from January up
            # to the annual cap before the $20 general and $65 + IRWE + 1/2
            # earned disregards.
            mn_student_excl = np.zeros_like(mn_earned, dtype=np.float64)
            if np.any(st_t == st_vals.VA):
                stu_p = ssi_ex.blind_or_disabled_working_student
                tp_yr = target_period.this_year
                is_va_student = (
                    (st_t == st_vals.VA)
                    & person("is_full_time_student", tp_yr)
                    & (person("age", tp_yr) < stu_p.age_limit)
                    & (
                        person("is_blind", tp_yr)
                        | person("meets_ssi_disability_criteria", tp_yr)
                    )
                )
                if np.any(is_va_student):
                    stu_mo = float(stu_p.amount)
                    stu_cap = float(stu_p.cap)
                    used_excl = np.zeros_like(mn_earned, dtype=np.float64)
                    cur_m = target_period.start.month
                    for prev_m in range(1, cur_m):
                        prev_p = target_period.offset(prev_m - cur_m, "month")
                        prev_e = _recover_cents(
                            max_(
                                person(
                                    "medicaid_ltss_qit_adjusted_earned_income", prev_p
                                ),
                                0,
                            )
                        )
                        prev_ex = np.minimum(
                            np.minimum(stu_mo, prev_e),
                            np.maximum(stu_cap - used_excl, 0.0),
                        )
                        used_excl = used_excl + prev_ex
                    cur_stu_ex = np.minimum(
                        np.minimum(stu_mo, mn_earned),
                        np.maximum(stu_cap - used_excl, 0.0),
                    )
                    mn_student_excl = np.where(is_va_student, cur_stu_ex, 0.0)
            mn_earned_after_student = np.maximum(mn_earned - mn_student_excl, 0.0)
            mn_irwe = _recover_cents(
                max_(
                    person(
                        "medicaid_ltss_excluded_impairment_related_work_expenses",
                        target_period,
                    ),
                    0,
                )
            )
            mn_countable_earned = np.maximum(
                mn_earned_after_student
                - mn_unused_general
                - float(ssi_ex.earned)
                - mn_irwe,
                0.0,
            ) * (1.0 - float(ssi_ex.earned_share))
            abd_mn_ci = mn_unearned - mn_unearned_disregard + mn_countable_earned

            ov_t = person("medicaid_ltss_countable_income_override", target_period)
            ov_res_t = person(
                "medicaid_ltss_countable_income_precision_residual", target_period
            )
            has_ov = ov_t >= 0
            ov64 = _with_residual64(ov_t, ov_res_t)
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
            direct_holder_override = (
                countable_h is not None
                and target_period
                in countable_h.get_input_periods(branch_name=branch_name)
            ) or (
                ind_h is not None
                and target_period in ind_h.get_input_periods(branch_name=branch_name)
            )
            no_gross = (mn_earned == 0.0) & (mn_unearned_gross == 0.0)
            if np.any(has_ov):
                abd_mn_ci = np.where(
                    has_ov & no_gross,
                    np.maximum(ov64 - float(ssi_ex.general), 0.0),
                    abd_mn_ci,
                )
            elif direct_holder_override:
                inc_t = _with_residual64(
                    person("medicaid_ltss_countable_income", target_period),
                    ov_res_t,
                )
                per_person_direct = no_gross & (inc_t > 0.0)
                abd_mn_ci = np.where(
                    per_person_direct,
                    np.maximum(inc_t - float(ssi_ex.general), 0.0),
                    abd_mn_ci,
                )
            exp_t = max_(
                person("medicaid_ltss_medically_needy_expenses", target_period), 0
            )
            exp_res_t = person(
                "medicaid_ltss_medically_needy_expenses_precision_residual",
                target_period,
            )
            # VA and PA only deduct medicaid_ltss_medically_needy_expenses in
            # months where explicitly supplied (preventing one-time expenses
            # from carrying across months while preserving WA carry-forward).
            exp_explicit = np.ones(person.count, dtype=bool)
            if getattr(person, "simulation", None) is not None:
                exp_mk_h = person.get_holder(
                    "medicaid_ltss_medically_needy_expenses_explicit_marker"
                )
                exp_h = person.get_holder("medicaid_ltss_medically_needy_expenses")
                if exp_mk_h is not None and exp_mk_h.get_input_periods(
                    branch_name=branch_name
                ):
                    exp_explicit = np.asarray(
                        person(
                            "medicaid_ltss_medically_needy_expenses_explicit_marker",
                            target_period,
                        ),
                        dtype=bool,
                    )
                elif exp_h is not None and exp_h.get_input_periods(
                    branch_name=branch_name
                ):
                    has_tp = target_period in exp_h.get_input_periods(
                        branch_name=branch_name
                    )
                    exp_explicit = np.full(person.count, has_tp, dtype=bool)
            coc_t = max_(person("medicaid_ltss_cost_of_care", target_period), 0)
            coc_res_t = person(
                "medicaid_ltss_cost_of_care_precision_residual", target_period
            )
            mn_exp64 = np.where(exp_explicit, _with_residual64(exp_t, exp_res_t), 0.0)
            coc64 = _with_residual64(coc_t, coc_res_t)
            return abd_mn_ci - mn_exp64 - coc64

        va_group = person("va_medicaid_ltss_locality_group", period)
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
        cur_month_balance = _abd_mn_month_balance(period)
        va_institutional_mn_eligible = (
            (state == states.VA)
            & (setting == settings.INSTITUTIONAL)
            & (
                np.round(np.maximum(cur_month_balance, 0.0), 6)
                <= np.round(va_mn_limit, 6)
            )
        )
        pa_mn_active = (
            (state == states.PA)
            & (setting == settings.INSTITUTIONAL)
            & (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
        )
        if np.any(pa_mn_active):
            pa_raw_lens = np.clip(
                np.asarray(
                    person("pa_medicaid_ltss_mno_budget_months", period),
                    dtype=int,
                ),
                1,
                6,
            )
            pa_short_ok = np.asarray(
                person("pa_medicaid_ltss_mno_shortened_budget_permitted", period),
                dtype=bool,
            )
            pa_budget_lens = np.where(pa_short_ok, pa_raw_lens, 6)
            pa_start_offsets = np.clip(
                np.asarray(
                    person("pa_medicaid_ltss_mno_budget_start_offset", period),
                    dtype=int,
                ),
                0,
                np.maximum(pa_budget_lens - 1, 0),
            )
            pa_budget_balance = np.zeros(person.count, dtype=np.float64)
            pa_budget_limit = np.zeros(person.count, dtype=np.float64)
            month_cache = {0: cur_month_balance}
            limit_cache = {0: float(p.pa.medically_needy.income_level)}
            unique_windows = {
                (int(pa_start_offsets[i]), int(pa_budget_lens[i]))
                for i in np.flatnonzero(pa_mn_active)
            }
            for start_off, b_len in unique_windows:
                win_mask = (
                    pa_mn_active
                    & (pa_start_offsets == start_off)
                    & (pa_budget_lens == b_len)
                )
                win_bal = np.zeros(person.count, dtype=np.float64)
                win_lim = 0.0
                for k in range(b_len):
                    rel = k - start_off
                    if rel not in month_cache:
                        m_period = period.offset(rel, "month")
                        month_cache[rel] = _abd_mn_month_balance(m_period)
                        limit_cache[rel] = float(
                            parameters(
                                m_period
                            ).gov.hhs.medicaid.eligibility.long_term_care.financial.pa.medically_needy.income_level
                        )
                    win_bal = win_bal + month_cache[rel]
                    win_lim += limit_cache[rel]
                pa_budget_balance = np.where(win_mask, win_bal, pa_budget_balance)
                pa_budget_limit = np.where(win_mask, win_lim, pa_budget_limit)
            pa_institutional_mn_eligible = pa_mn_active & (
                np.round(np.maximum(pa_budget_balance, 0.0), 6)
                <= np.round(pa_budget_limit, 6)
            )
        else:
            pa_institutional_mn_eligible = np.zeros_like(
                va_institutional_mn_eligible, dtype=bool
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
