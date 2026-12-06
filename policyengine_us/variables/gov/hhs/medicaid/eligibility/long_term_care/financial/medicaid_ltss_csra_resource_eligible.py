from policyengine_us.model_api import *


class medicaid_ltss_csra_resource_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Meets modeled Medicaid LTSS resource threshold"
    definition_period = MONTH
    documentation = (
        "Tests comprehensive LTSS resources derived from each person's "
        "own countable-resource inventory. Texas, Delaware, New Jersey, "
        "Florida, and Colorado use the SSI resource limits (1 TAC 358.323 "
        "and 358.437; DSSM 20100.2.2 and 20300; N.J.A.C. 10:71-4.5(c)-(d); "
        "Fla. Admin. Code Ann. R. 65A-1.712(1) and 65A-1.716(5)(a)1; "
        "10 CCR 2505-10 § 8.100.7.C.2.a); Washington uses its own "
        "resource standard (WAC 182-513-1350). For an applicant with a "
        "community spouse, Texas, Delaware, New Jersey, and post-July 2003 "
        "Washington calculate the initial CSRA as the greater of the "
        "applicable floor or the fixed statutory one-half of the couple's "
        "snapshot resources under 42 USC 1396r-5(c)(1)(A)(ii) and (f)(2)(A), "
        "capped at the federal maximum. Florida allocates the flat federal "
        "maximum (Fla. Admin. Code Ann. R. 65A-1.712(4)(c) and "
        "65A-1.716(5)(c)1), and Colorado allocates the couple's total "
        "countable resources up to the federal maximum at intake (10 CCR "
        "2505-10 § 8.100.7.M.1.a). Texas, Delaware, and New Jersey use the "
        "first-period snapshot; Washington uses the first day of the beginning month "
        "of the most recent continuous period under WAC 182-513-1355(2)-(4). "
        "Washington instead allocates the federal maximum for continuous "
        "periods starting October 1989 through July 2003. For pre-October "
        "1989 periods there is no CSRA: at both initial and continuing "
        "determinations, one-half of the sum of applicant-sole resources "
        "and the full jointly titled balance is tested against the individual limit, "
        "excluding spouse-sole resources. Those ownership balances are "
        "separate leaf inputs because attributed totals do not reveal title. "
        "Both ownership balances must be reported as nonnegative amounts; "
        "their minus-one defaults mark omitted facts and fail this historical "
        "resource screen closed. Explicit zero balances remain valid. "
        "There is a new determination after a break of at least 30 consecutive "
        "days under WAC 182-513-1350(3)(b)(vi)(A). Texas and New Jersey use "
        "the federal minimum as their floor; Delaware's $25,000 state spousal "
        "share (DSSM 20910.10) sits below the federal minimum, which therefore "
        "governs; Washington's state spousal resource standard sits above it. "
        "Initial eligibility tests both spouses' current resources against "
        "the CSRA plus the applicant's resource limit. For periods starting "
        "on or after October 1989, after the eligibility month in the same "
        "continuous LTSS period, set "
        "medicaid_ltss_is_initial_eligibility_determination to false: community "
        "spouse resources are excluded under 42 USC 1396r-5(c)(4), DSSM 20980, "
        "N.J.A.C. 10:71-4.8(a)3, FL ESS §1640.0315, and 10 CCR 2505-10 "
        "§ 8.100.7.M.1. In New Jersey, Florida, Colorado, Ohio, Oregon, "
        "Alabama, Georgia, Indiana, and Idaho, applicant-held protected "
        "CSRA resources awaiting transfer within an active transfer window "
        "(medicaid_ltss_csra_resources_awaiting_transfer, capped at the "
        "modeled CSRA) are disregarded during continuing eligibility before "
        "testing the remaining applicant resources against the individual "
        "limit. In Ohio (Ohio Admin. Code 5160:1-6-04(E)(6)), Oregon, "
        "Alabama (Ala. Admin. Code r. 560-X-25-.16(10)-(11)), Georgia, "
        "Indiana, and Idaho, setting "
        "medicaid_ltss_community_spouse_refusal_exception to true at initial "
        "eligibility applies the 42 USC 1396r-5(c)(3) support-assignment / "
        "incapacity / undue-hardship exception, testing only the applicant's "
        "own resources (or solely owned/titled resources in Ohio when "
        "oh_medicaid_ltss_solely_owned_countable_resources is supplied) "
        "against the individual limit. Court and "
        "fair-hearing adjustments, resource-hardship overrides, and "
        "detailed state asset exclusions are not modeled. Note on numeric "
        "precision: PolicyEngine Core stores float currency inputs as "
        "IEEE-754 float32, which preserves every cent injectively below "
        "$131,072 (half-ULP < $0.005), where this formula applies exact "
        "cent recovery; for individual resource balances at or above "
        "$131,072 (ULP >= $0.015625), adjacent one-cent inputs such as "
        "$132,000.01 and $132,000.02 quantize to identical float32 bit "
        "patterns at input ingestion before formulas execute, so pairs "
        "involving any balance >= $131,072 use symmetric float32 "
        "arithmetic rather than asymmetric one-sided cent recovery."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/42/1396r-5#f_2",
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title42/html/USCODE-2024-title42-chap7-subchapXIX-sec1396r-5.htm",
        "https://www.law.cornell.edu/regulations/texas/1-Tex-Admin-Code-SS-358-323",
        "https://fhb.hhs.texas.gov/sites/default/files/documents/mepd-26-2.pdf#page=465",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=10",
        "https://dhss.delaware.gov/wp-content/uploads/sites/11/2026/06/2026-SSI-Related-Income-Standards-and-Medicare-Premiums.pdf#page=2",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=69",
        "https://regulations.delaware.gov/api/AdminCode/title16/20000/61c317a6-5b56-4745-83ff-60107295dd03#page=71",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1350",
        "https://app.leg.wa.gov/wac/default.aspx?cite=182-513-1355",
        "https://www.hca.wa.gov/assets/free-or-low-cost/income-standards-20260101.pdf#page=3",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-5",
        "https://www.law.cornell.edu/regulations/new-jersey/N-J-A-C-10-71-4-8",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-712",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-65A-1-716",
        "https://ffic.myflfamilies.com/manual/1630.pdf#page=16",
        "https://www.sos.state.co.us/CCR/DisplayRule.do?action=ruleinfo&ruleId=2918",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-3-05.1",
        "https://codes.ohio.gov/ohio-administrative-code/rule-5160:1-6-04",
        "https://secure.sos.state.or.us/oard/view.action?ruleNumber=461-160-0015",
        "https://secure.sos.state.or.us/oard/viewSingleRule.action?ruleVrsnRsn=329896",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.06",
        "https://www.law.cornell.edu/regulations/alabama/Ala-Admin-Code-r-560-X-25-.16",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/2502/",
        "https://pamms.dhs.ga.gov/dfcs/medicaid/appendix-a1/2026-abd-limits/",
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-14",
        "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=54",
    )

    def formula_2026_01_01(person, period, parameters):
        p = parameters(period).gov.hhs.medicaid.eligibility.long_term_care.financial
        state = person.household("state_code", period)
        states = state.possible_values
        pathway = person("medicaid_ltss_financial_pathway", period)
        pathways = pathway.possible_values
        assistance_unit_size = person("medicaid_ltss_assistance_unit_size", period)
        resources = person("medicaid_ltss_countable_resources", period)

        ssi_resource_limit = parameters(period).gov.ssa.ssi.eligibility.resources.limit
        texas_or_delaware = (state == states.TX) | (state == states.DE)
        transfer_window_state = (
            (state == states.NJ)
            | (state == states.FL)
            | (state == states.CO)
            | (state == states.OH)
            | (state == states.OR)
            | (state == states.AL)
            | (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
        )
        individual_ssi_resource_state = texas_or_delaware | transfer_window_state
        resource_limit = select(
            [
                individual_ssi_resource_state & (assistance_unit_size == 1),
                texas_or_delaware & (assistance_unit_size == 2),
                (state == states.WA) & (assistance_unit_size == 1),
            ],
            [
                ssi_resource_limit.individual,
                ssi_resource_limit.couple,
                p.wa.resources.individual,
            ],
            default=0,
        )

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

        resources64 = _recover_cents(resources)
        resources_cents = np.asarray(
            person("medicaid_ltss_countable_resources_cents", period), dtype=np.int64
        )
        spouse_resources_cents = np.asarray(
            person("medicaid_ltss_community_spouse_countable_resources_cents", period),
            dtype=np.int64,
        )
        has_res_cents = resources_cents >= 0
        has_sp_cents = spouse_resources_cents >= 0
        resources64 = where(has_res_cents, resources_cents / 100.0, resources64)
        resource_limit64 = _recover_cents(resource_limit)
        has_community_spouse = person("medicaid_ltss_has_community_spouse", period)
        # IDAPA 16.03.05.761-.767: when an Idaho non-FSI two-spouse couple
        # uses the shared community-property method for income, both spouses'
        # countable resources must also be evaluated under the 50/50 CP
        # method rather than mixing CP income with SSI-attributed resources.
        id_non_fsi_couple = (
            (state == states.ID)
            & ~has_community_spouse
            & (person.marital_unit.nb_persons() == 2)
        )
        if np.any(id_non_fsi_couple):
            from policyengine_us.variables.gov.hhs.medicaid.eligibility.long_term_care.financial.medicaid_ltss_individual_countable_income import (
                _compute_individual_income_and_id_non_fsi_cp,
            )

            _, id_shared_cp_unit = _compute_individual_income_and_id_non_fsi_cp(
                person, period, parameters
            )
            # IDAPA 16.03.05.764: split only marital community resources 50/50
            # while each spouse retains 100% of legally separate resources.
            id_sep_res64 = np.minimum(
                _recover_cents(
                    max_(
                        person("medicaid_ltss_applicant_separate_resources", period), 0
                    )
                ),
                resources64,
            )
            id_comm_res64 = np.maximum(resources64 - id_sep_res64, 0.0)
            id_cp_res64 = person.marital_unit.sum(id_comm_res64) / 2.0 + id_sep_res64
            no_cs_resources64 = where(
                id_shared_cp_unit,
                id_cp_res64,
                resources64,
            )
        else:
            no_cs_resources64 = resources64
        no_community_spouse_eligible = np.round(no_cs_resources64, 6) <= np.round(
            resource_limit64, 6
        )

        csra = person("medicaid_ltss_csra", period)
        csra64 = _recover_cents(csra)
        spouse_resources = person(
            "medicaid_ltss_community_spouse_countable_resources",
            period,
        )
        spouse_resources64 = _recover_cents(spouse_resources)
        spouse_resources64 = where(
            has_sp_cents, spouse_resources_cents / 100.0, spouse_resources64
        )
        resources_f32 = np.asarray(resources, dtype=np.float32)
        spouse_resources_f32 = np.asarray(spouse_resources, dtype=np.float32)
        res_r2 = np.round(resources_f32.astype(np.float64), 2)
        sp_r2 = np.round(spouse_resources_f32.astype(np.float64), 2)
        res_unique_cent = (
            (res_r2.astype(np.float32) == resources_f32)
            & (np.round(res_r2 - 0.01, 2).astype(np.float32) != resources_f32)
            & (np.round(res_r2 + 0.01, 2).astype(np.float32) != resources_f32)
        )
        sp_unique_cent = (
            (sp_r2.astype(np.float32) == spouse_resources_f32)
            & (np.round(sp_r2 - 0.01, 2).astype(np.float32) != spouse_resources_f32)
            & (np.round(sp_r2 + 0.01, 2).astype(np.float32) != spouse_resources_f32)
        )
        res_subcent = (
            0.5 * np.spacing(np.abs(resources_f32)).astype(np.float64) < 0.005
        ) & (res_r2.astype(np.float32) != resources_f32)
        sp_subcent = (
            0.5 * np.spacing(np.abs(spouse_resources_f32)).astype(np.float64) < 0.005
        ) & (sp_r2.astype(np.float32) != spouse_resources_f32)
        batch3_state = (
            (state == states.GA) | (state == states.IN) | (state == states.ID)
        )
        sym_res_f64 = where(res_unique_cent, res_r2, resources_f32.astype(np.float64))
        sym_sp_f64 = where(
            sp_unique_cent, sp_r2, spouse_resources_f32.astype(np.float64)
        )
        float_couple_resources = where(
            res_unique_cent & sp_unique_cent,
            res_r2 + sp_r2,
            where(
                batch3_state & (res_subcent | sp_subcent),
                sym_res_f64 + sym_sp_f64,
                (resources_f32 + spouse_resources_f32).astype(np.float64),
            ),
        )
        exact_res_for_sum = where(
            has_res_cents,
            resources_cents / 100.0,
            sym_res_f64,
        )
        exact_sp_for_sum = where(
            has_sp_cents,
            spouse_resources_cents / 100.0,
            sym_sp_f64,
        )
        current_couple_resources = where(
            has_res_cents | has_sp_cents,
            exact_res_for_sum + exact_sp_for_sum,
            float_couple_resources,
        )
        is_initial_determination = person(
            "medicaid_ltss_is_initial_eligibility_determination", period
        )
        co_prior_award = person("co_medicaid_ltss_prior_csra_award", period)
        transfer_cap = where(
            state == states.CO,
            where(co_prior_award >= 0, co_prior_award, p.federal.csra.maximum),
            csra,
        )
        raw_awaiting_transfer = person(
            "medicaid_ltss_csra_resources_awaiting_transfer", period
        )
        awaiting_transfer = where(
            transfer_window_state,
            np.minimum(
                np.maximum(_recover_cents(raw_awaiting_transfer), 0.0),
                _recover_cents(transfer_cap),
            ),
            0.0,
        )
        # Preserve exact float32 cancellation when either operand exceeds
        # $131,072 (half_ulp >= 0.005) rather than cent-recovering only one
        # side of the subtraction (e.g. $132,000.03 - $130,000.03 = $2,000),
        # while always honoring explicit exact-cent applicant overrides.
        resources_f32 = np.asarray(resources, dtype=np.float32)
        awaiting_f32 = where(
            transfer_window_state,
            np.minimum(
                np.maximum(np.asarray(raw_awaiting_transfer, dtype=np.float32), 0.0),
                np.asarray(transfer_cap, dtype=np.float32),
            ),
            np.float32(0.0),
        )
        await_r2 = np.round(awaiting_f32.astype(np.float64), 2)
        await_unique_cent = (
            (await_r2.astype(np.float32) == awaiting_f32)
            & (np.round(await_r2 - 0.01, 2).astype(np.float32) != awaiting_f32)
            & (np.round(await_r2 + 0.01, 2).astype(np.float32) != awaiting_f32)
        )
        await_u64 = where(await_unique_cent, await_r2, awaiting_f32.astype(np.float64))
        res_cent_exact = has_res_cents | (
            0.5 * np.spacing(np.abs(resources_f32)).astype(np.float64) < 0.005
        )
        await_cent_exact = (
            0.5 * np.spacing(np.abs(awaiting_f32)).astype(np.float64) < 0.005
        )
        both_cent_injective = res_cent_exact & await_cent_exact
        continuing_applicant_resources = np.maximum(
            where(
                both_cent_injective,
                resources64 - awaiting_transfer,
                where(
                    has_res_cents,
                    resources64 - await_u64,
                    where(
                        res_unique_cent & await_unique_cent,
                        res_r2 - await_r2,
                        resources_f32.astype(np.float64)
                        - awaiting_f32.astype(np.float64),
                    ),
                ),
            ),
            0.0,
        )
        spousal_refusal_state = (
            (state == states.OH)
            | (state == states.OR)
            | (state == states.AL)
            | (state == states.GA)
            | (state == states.IN)
            | (state == states.ID)
        )
        spousal_refusal_exception = spousal_refusal_state & person(
            "medicaid_ltss_community_spouse_refusal_exception", period
        )
        oh_solely_owned = person(
            "oh_medicaid_ltss_solely_owned_countable_resources", period
        )
        refusal_tested_resources = where(
            (state == states.OH) & (oh_solely_owned >= 0),
            _recover_cents(oh_solely_owned),
            resources64,
        )
        ordinary_initial_eligible = np.round(current_couple_resources, 6) <= np.round(
            csra64 + resource_limit64, 6
        )
        initial_community_spouse_eligible = ordinary_initial_eligible | (
            spousal_refusal_exception
            & (np.round(refusal_tested_resources, 6) <= np.round(resource_limit64, 6))
        )
        community_spouse_eligible = (assistance_unit_size == 1) & where(
            is_initial_determination,
            initial_community_spouse_eligible,
            np.round(continuing_applicant_resources, 6)
            <= np.round(resource_limit64, 6),
        )
        start_year = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_year", period
        )
        start_month = person(
            "wa_medicaid_ltss_most_recent_institutionalization_start_month", period
        )
        onset = start_year * 100 + start_month
        valid_onset = (
            (start_year >= 1)
            & (start_month >= 1)
            & (start_month <= 12)
            & (onset <= period.start.year * 100 + period.start.month)
        )
        # WAC 182-513-1355(2)(a) counts one-half of the sum of applicant-sole
        # resources and the full joint balance, excluding spouse-sole resources. This
        # rule continues for pre-1989 periods at redeterminations as well.
        solely_owned = person(
            "wa_medicaid_ltss_solely_owned_countable_resources", period
        )
        jointly_owned = person(
            "wa_medicaid_ltss_jointly_owned_countable_resources", period
        )
        ownership_facts_valid = (solely_owned >= 0) & (jointly_owned >= 0)
        pre_1989_resources = (
            solely_owned + jointly_owned
        ) * p.wa.csra.pre_1989_resource_share
        community_spouse_eligible = where(
            (state == states.WA) & (onset < p.wa.csra.maximum_regime_start),
            (assistance_unit_size == 1)
            & ownership_facts_valid
            & (pre_1989_resources <= resource_limit),
            community_spouse_eligible,
        ) & ((state != states.WA) | valid_onset)
        modeled_pathway = pathway != pathways.UNMODELED

        return modeled_pathway & where(
            has_community_spouse,
            community_spouse_eligible,
            no_community_spouse_eligible,
        )
