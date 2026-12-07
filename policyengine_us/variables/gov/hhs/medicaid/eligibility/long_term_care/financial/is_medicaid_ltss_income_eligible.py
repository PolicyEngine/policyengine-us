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
        "R. 6.3(A)(2)."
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
        # Preserve exact float64 individual countable income for sub-cent
        # annual/12 boundaries (e.g., GA $2,981.99993625 < $2,982 or IN
        # $2,982.00006833 > $2,982) when medicaid_ltss_countable_income and
        # medicaid_ltss_individual_countable_income are unmodified baseline
        # formulas without direct overrides.
        sim = getattr(person, "simulation", None)
        branch_name = getattr(sim, "branch_name", "default")
        use_exact_ind_64 = False
        if sim is not None:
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
                vf = v_obj.get_formula(period)
                bf = b_obj.get_formula(period)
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
                return vf is bf or (
                    vf is not None
                    and bf is not None
                    and getattr(vf, "__code__", None) == getattr(bf, "__code__", None)
                )

            use_exact_ind_64 = _unmodified_no_direct_input(
                "medicaid_ltss_countable_income"
            ) and _unmodified_no_direct_input(
                "medicaid_ltss_individual_countable_income"
            )
        if use_exact_ind_64:
            au_size = person("medicaid_ltss_assistance_unit_size", period)
            if np.any(au_size == 1):
                from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_individual_countable_income import (
                    _compute_individual_income_and_id_non_fsi_cp,
                )

                exact_ind_64, _ = _compute_individual_income_and_id_non_fsi_cp(
                    person, period, parameters
                )
                income_cents = where(au_size == 1, exact_ind_64, income_cents)
        ms_acute_only_hospital = person(
            "medicaid_ltss_is_hospital_inpatient", period
        ) & person("ms_medicaid_ltss_is_acute_care_only_hospital_stay", period)
        ms_valid_non_hospital_income_trust = (
            (state == states.MS)
            & ~ms_acute_only_hospital
            & person("ms_medicaid_ltss_has_valid_income_trust", period)
        )
        special_income_eligible = (
            where(
                (state == states.GA) | (state == states.MS),
                np.round(income_cents, 9) < np.round(limit_cents, 9),
                np.round(income_cents, 9) <= np.round(limit_cents, 9),
            )
            | ms_valid_non_hospital_income_trust
        )

        medically_needy_expenses = _recover_cents(
            person("medicaid_ltss_medically_needy_expenses", period)
        )
        cost_of_care = _recover_cents(person("medicaid_ltss_cost_of_care", period))
        wa_mn_level = float(p.wa.medically_needy.income_level)
        washington_institutional_mn_eligible = (setting == settings.INSTITUTIONAL) & (
            np.round(np.maximum(income_cents - medically_needy_expenses, 0.0), 9)
            <= np.round(cost_of_care, 9)
        )
        washington_hcbs_mn_eligible = (setting == settings.HCBS) & (
            np.round(
                np.maximum(
                    income_cents - medically_needy_expenses - cost_of_care,
                    0.0,
                ),
                9,
            )
            <= np.round(wa_mn_level, 9)
        )

        return ((pathway == pathways.SPECIAL_INCOME) & special_income_eligible) | (
            (pathway == pathways.INSTITUTIONAL_MEDICALLY_NEEDY)
            & (state == states.WA)
            & (washington_institutional_mn_eligible | washington_hcbs_mn_eligible)
        )
