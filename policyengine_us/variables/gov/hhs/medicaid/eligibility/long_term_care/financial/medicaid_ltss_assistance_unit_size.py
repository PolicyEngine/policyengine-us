from policyengine_us.model_api import *


class medicaid_ltss_assistance_unit_size(Variable):
    value_type = int
    entity = Person
    label = "Medicaid LTSS assistance unit size"
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Delaware's assistance unit is derived from the spouses' service "
        "requests or receipt, location, and completed months together in "
        "the same institutional facility (DSSM 20810). A two-person marital "
        "unit requesting or receiving services in the same facility must "
        "use couple budgeting until six completed months there; at six "
        "months the couple's reported "
        "de_medicaid_ltss_post_six_month_budget_election selects individual "
        "or couple budgeting. When that election is NOT_SUPPLIED, the "
        "model uses whichever budget allows more spouses to pass both "
        "income and resource thresholds, choosing individual budgets in "
        "a tie. Outside that same-facility post-six-month window, a "
        "reported election has no effect. Both spouses receive the same "
        "budget. HCBS "
        "spouses requesting or receiving services at the same address use "
        "couple standards without a six-month election. Other Delaware "
        "applicants use an individual budget. This derives the budgeting "
        "unit independently of whether a financial pathway is modeled. "
        "Outside Delaware, supply the separate "
        "medicaid_ltss_non_delaware_assistance_unit_size input: use two only "
        "where both spouses are candidates for a couple budget. Texas "
        "spouses in the same institutional setting are tested as a "
        "couple first; G-6120 requires individual budgets when that "
        "couple exceeds either its income or resource limit. Report one "
        "for separate institutional settings or an individual applicant. "
        "A couple-sized unit with a community-spouse flag is inconsistent "
        "and remains a couple unit so the resource screen fails closed. "
        "The outside-Delaware default zero and "
        "unsupported sizes fail closed. Income and resources are supplied "
        "for each person and combined internally for a couple budget."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.602",
        "https://fhb.hhs.texas.gov/handbooks/medicaid-elderly-people-disabilities-handbook/g-6100-institutional-eligibility-budgets",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-358-436",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=67",
    )

    def formula_2026_01_01(person, period, parameters):
        state = person.household("state_code", period)
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        fbr = parameters(period).gov.ssa.ssi.amount
        resources_limit = parameters(period).gov.ssa.ssi.eligibility.resources.limit

        is_couple = person.marital_unit.nb_persons() == 2
        same_facility = is_couple & person.marital_unit(
            "medicaid_ltss_spouses_requesting_or_receiving_institutional_services_in_same_facility",
            period,
        )
        months_together = person.marital_unit(
            "medicaid_ltss_spouses_months_in_same_institutional_facility", period
        )
        same_address_hcbs = is_couple & person.marital_unit(
            "medicaid_ltss_spouses_requesting_or_receiving_hcbs_at_same_address",
            period,
        )

        # The fallback compares both candidate budgets without reading any
        # output dependent on the elected unit, avoiding a calculation cycle.
        individual_resources = person(
            "medicaid_ltss_individual_countable_resources", period
        )
        branch_name = getattr(person.simulation, "branch_name", "default")
        indiv_holder = (
            person.get_holder("medicaid_ltss_individual_countable_income")
            if getattr(person, "simulation", None) is not None
            else None
        )
        indiv_direct_input = (
            indiv_holder is not None
            and period in indiv_holder.get_input_periods(branch_name=branch_name)
        )
        indiv_reformed = False
        if getattr(person, "simulation", None) is not None:
            from policyengine_us.system import system as _baseline_system

            var_obj = person.simulation.tax_benefit_system.variables.get(
                "medicaid_ltss_individual_countable_income"
            )
            base_obj = _baseline_system.variables.get(
                "medicaid_ltss_individual_countable_income"
            )
            if var_obj is None or base_obj is None:
                indiv_reformed = True
            else:
                var_fn = var_obj.get_formula(period)
                base_fn = base_obj.get_formula(period)
                indiv_abolished = False
                try:
                    abolitions = parameters(period).gov.abolitions
                    indiv_abolished = (
                        "medicaid_ltss_individual_countable_income" in abolitions
                        and bool(
                            abolitions["medicaid_ltss_individual_countable_income"]
                        )
                    )
                except Exception:
                    pass
                var_end = getattr(var_obj, "end", None)
                base_end = getattr(base_obj, "end", None)
                end_changed = False
                if var_end != base_end:
                    period_start = str(period.start)
                    var_ended = var_end is not None and str(var_end) < period_start
                    base_ended = base_end is not None and str(base_end) < period_start
                    end_changed = var_ended != base_ended
                indiv_reformed = (
                    getattr(var_obj, "is_neutralized", False)
                    or getattr(var_obj, "is_deleted", False)
                    or indiv_abolished
                    or end_changed
                    or getattr(var_obj, "defined_for", None) is not None
                    or getattr(var_obj, "default_value", 0) != 0
                    or getattr(var_obj, "adds", None) is not None
                    or getattr(var_obj, "subtracts", None) is not None
                    or (
                        var_fn is not base_fn
                        and (
                            var_fn is None
                            or base_fn is None
                            or getattr(var_fn, "__code__", None)
                            != getattr(base_fn, "__code__", None)
                        )
                    )
                )
        reported_unit = person(
            "medicaid_ltss_non_delaware_assistance_unit_size", period
        )
        has_de = bool(np.any(state == state.possible_values.DE))
        has_tx = bool(np.any(state == state.possible_values.TX))
        if not has_de and not has_tx:
            return reported_unit

        if has_de:
            if (
                not np.any(
                    (state == state.possible_values.ID)
                    | (state == state.possible_values.AZ)
                )
                or indiv_direct_input
                or indiv_reformed
            ):
                individual_income = person(
                    "medicaid_ltss_individual_countable_income", period
                )
            else:
                if getattr(person, "simulation", None) is not None:
                    _sh = getattr(person.simulation, "_store_history", None)
                    if _sh is not None:
                        from policyengine_core.data_storage.store_history import (
                            next_sequence_number,
                        )

                        _sh.record_store(
                            "medicaid_ltss_individual_countable_income",
                            period,
                            next_sequence_number(),
                        )

                # Compute Delaware's individual SSI-disregard budget in float64
                # with exact cent recovery matching
                # medicaid_ltss_individual_countable_income so mixed ID+DE
                # simulations never diverge or create a cycle.
                def _recover_cents(values):
                    arr32 = np.asarray(values, dtype=np.float32)
                    arr64 = arr32.astype(np.float64)
                    rounded = np.round(arr64, 2)
                    half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
                    return np.where(
                        (half_ulp < 0.005)
                        & (np.abs(arr64 - rounded) <= half_ulp * 1.01),
                        rounded,
                        arr64,
                    )

                ssi_excl = parameters(period).gov.ssa.ssi.income.exclusions
                de_e = _recover_cents(
                    person("medicaid_ltss_qit_adjusted_earned_income", period)
                )
                de_u = _recover_cents(
                    person("medicaid_ltss_qit_adjusted_unearned_income", period)
                )
                de_nb = _recover_cents(
                    person("medicaid_ltss_qit_adjusted_needs_based_income", period)
                )
                de_irwe = _recover_cents(
                    person(
                        "medicaid_ltss_excluded_impairment_related_work_expenses",
                        period,
                    )
                )
                de_u_dis = np.minimum(
                    np.maximum(de_u - de_nb, 0.0), float(ssi_excl.general)
                )
                de_rem_gen = np.maximum(float(ssi_excl.general) - de_u_dis, 0.0)
                de_ce = np.maximum(
                    de_e - de_rem_gen - float(ssi_excl.earned) - de_irwe, 0.0
                ) * (1.0 - float(ssi_excl.earned_share))
                de_ord = de_u - de_u_dis + de_ce
                de_gross = de_e + de_u
                de_cs = de_gross - np.minimum(
                    np.maximum(de_gross - de_nb, 0.0), float(ssi_excl.general)
                )
                individual_income = np.asarray(
                    where(
                        person("medicaid_ltss_has_community_spouse", period),
                        de_cs,
                        de_ord,
                    ),
                    dtype=np.float32,
                )
            individual_passes = (
                individual_income <= p.de.special_income_limit.rate * fbr.individual
            ) & (individual_resources <= resources_limit.individual)
            individual_eligible_spouses = person.marital_unit.sum(individual_passes)
            couple_income = person("medicaid_ltss_couple_countable_income", period)
            couple_resources = person.marital_unit.sum(individual_resources)
            couple_passes = (
                couple_income <= p.de.special_income_limit.rate * fbr.couple
            ) & (couple_resources <= resources_limit.couple)
            couple_eligible_spouses = 2 * couple_passes
            favorable_couple_budget = (
                couple_eligible_spouses > individual_eligible_spouses
            )
            election = person.marital_unit(
                "de_medicaid_ltss_post_six_month_budget_election", period
            )
            election_values = election.possible_values
            elected_couple_budget = select(
                [
                    election == election_values.INDIVIDUAL,
                    election == election_values.COUPLE,
                ],
                [False, True],
                default=favorable_couple_budget,
            )
            # DSSM 20810 allows an election only after six completed months in
            # the same facility; mandatory institutional and HCBS units prevail.
            institutional_couple = same_facility & (
                (months_together < p.de.assistance_unit.same_facility_election_months)
                | elected_couple_budget
            )
            delaware_unit = where(same_address_hcbs | institutional_couple, 2, 1)
        else:
            delaware_unit = np.ones(person.count, dtype=np.int32)
            couple_income = person("medicaid_ltss_couple_countable_income", period)
            couple_resources = person.marital_unit.sum(individual_resources)

        if has_tx:
            texas_couple_limit = (
                p.tx.special_income_limit.rate
                * fbr.individual
                * p.tx.special_income_limit.couple_multiplier
            )

            def _recover_cents(values):
                arr32 = np.asarray(values, dtype=np.float32)
                arr64 = arr32.astype(np.float64)
                rounded = np.round(arr64, 2)
                half_ulp = 0.5 * np.spacing(np.abs(arr32)).astype(np.float64)
                return np.where(
                    np.abs(arr64 - rounded) <= half_ulp * 1.01, rounded, arr64
                )

            texas_couple_passes = (
                _recover_cents(couple_income) <= _recover_cents(texas_couple_limit)
            ) & (couple_resources <= resources_limit.couple)
            # G-6120: an ineligible institutional couple receives two individual
            # budgets. A community-spouse flag contradicts that couple contract.
            texas_fallback = (
                (state == state.possible_values.TX)
                & (reported_unit == 2)
                & ~person("medicaid_ltss_has_community_spouse", period)
                & ~texas_couple_passes
            )
            outside_delaware_unit = where(texas_fallback, 1, reported_unit)
        else:
            outside_delaware_unit = reported_unit
        return where(
            state == state.possible_values.DE, delaware_unit, outside_delaware_unit
        )
