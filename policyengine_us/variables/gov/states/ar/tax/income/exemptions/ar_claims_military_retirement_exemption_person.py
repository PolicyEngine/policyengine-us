from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_FIXED_INCOME_VARS = (
    "ar_agi_joint",
    "ar_agi_indiv",
    "ar_taxable_income_joint",
    "ar_taxable_income_indiv",
    "ar_net_taxable_income_joint",
    "ar_income_tax_before_non_refundable_credits_joint",
    "ar_income_tax_before_non_refundable_credits_indiv",
    "ar_income_tax_before_non_refundable_credits_unit",
    "ar_income_tax_before_refundable_credits",
    "ar_income_tax",
)


class ar_claims_military_retirement_exemption_person(Variable):
    value_type = bool
    entity = Person
    label = "Person claims the Arkansas military retirement exemption"
    documentation = (
        "Whether an Arkansas head or spouse claims the full military "
        "retirement exemption under A.C.A. § 26-51-307(e)-(f) (Act 358 of "
        "2023) rather than electing the civilian-only retirement exemption "
        "(or waiving both exemptions for Low Income Tax Tables)."
    )
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-307/",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2023R/Public/ACT358.pdf",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        p_ret = parameters(
            period
        ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
        mil_ret = person("ar_military_retirement_income_person", period)
        has_mil_ret = mil_ret > 0
        if not np.any(has_mil_ret):
            return has_mil_ret
        if not (
            p_ret.military_retirement_fully_exempt
            and p_ret.military_retirement_allows_remaining_cap
        ):
            return has_mil_ret

        sim = person.simulation
        if has_input_for_period(
            sim,
            "ar_capped_retirement_or_disability_benefits_exemption_person",
            period,
        ):
            capped = person(
                "ar_capped_retirement_or_disability_benefits_exemption_person",
                period,
            )
            return has_mil_ret & (capped >= mil_ret - 1e-3)

        if has_input_for_period(sim, "ar_exemptions", period):
            non_ret = person("us_govt_interest_person", period) + person(
                "ar_other_subtractions", period
            )
            supplied_ret = person("ar_exemptions", period) - non_ret
            return has_mil_ret & (supplied_ret >= mil_ret - 1e-3)

        if any(has_input_for_period(sim, v, period) for v in _FIXED_INCOME_VARS):
            return has_mil_ret

        tax_unit = person.tax_unit
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        in_ar = person.household("state_code", period) == StateCode.AR
        candidate = in_ar & head_or_spouse & has_mil_ret
        if not np.any(candidate):
            return has_mil_ret

        is_head = person("is_tax_unit_head", period)
        slot_a = candidate & is_head
        slot_b = candidate & ~is_head

        def eval_tax(claims_mask, tag):
            reserved = set(sim._get_visible_branch_names()) | set(sim.branches)
            suffix = 0
            branch_name = f"__ar_mil_ret_opt_{tag}"
            while branch_name in reserved:
                suffix += 1
                branch_name = f"__ar_mil_ret_opt_{tag}_{suffix}"
            branch = get_override_branch(
                sim,
                branch_name,
                period,
                {"ar_claims_military_retirement_exemption_person": claims_mask},
                inherit_calculated=False,
            )
            try:
                return tax_unit.project(branch.calculate("ar_income_tax", period))
            finally:
                sim.branches.pop(branch_name, None)

        keep_claims = has_mil_ret.copy()
        flip_a_claims = has_mil_ret ^ slot_a
        flip_b_claims = has_mil_ret ^ slot_b
        flip_both_claims = has_mil_ret ^ (slot_a | slot_b)

        keep_tax = eval_tax(keep_claims, "keep")
        if np.any(slot_a):
            flip_a_tax = eval_tax(flip_a_claims, "flip_a")
        else:
            flip_a_tax = np.full(person.count, np.inf)
        if np.any(slot_b):
            flip_b_tax = eval_tax(flip_b_claims, "flip_b")
        else:
            flip_b_tax = np.full(person.count, np.inf)
        if np.any(tax_unit.any(slot_a) & tax_unit.any(slot_b)):
            flip_both_tax = eval_tax(flip_both_claims, "flip_both")
        else:
            flip_both_tax = np.full(person.count, np.inf)

        tol = 1e-3
        gross_indiv = person("ar_gross_income_indiv", period)
        age_person = person("age", period)
        person_idx = np.arange(person.count, dtype=int)
        mr_a = tax_unit.sum(where(slot_a, mil_ret, 0.0))
        mr_b = tax_unit.sum(where(slot_b, mil_ret, 0.0))
        inc_a = tax_unit.sum(where(slot_a, gross_indiv, 0.0))
        inc_b = tax_unit.sum(where(slot_b, gross_indiv, 0.0))
        age_a = tax_unit.sum(where(slot_a, age_person, 0.0))
        age_b = tax_unit.sum(where(slot_b, age_person, 0.0))
        idx_a = tax_unit.sum(where(slot_a, person_idx, 0))
        idx_b = tax_unit.sum(where(slot_b, person_idx, 0))
        a_pref = where(
            np.abs(mr_a - mr_b) > 1e-6,
            mr_a < mr_b,
            where(
                np.abs(inc_a - inc_b) > 1e-6,
                inc_a < inc_b,
                where(np.abs(age_a - age_b) > 1e-6, age_a > age_b, idx_a < idx_b),
            ),
        )
        both_fin = np.isfinite(flip_a_tax) & np.isfinite(flip_b_tax)
        pick_a = where(
            both_fin & (np.abs(flip_a_tax - flip_b_tax) <= tol),
            a_pref,
            flip_a_tax < flip_b_tax,
        )
        best_single_tax = where(pick_a, flip_a_tax, flip_b_tax)
        best_single_claims = where(pick_a, flip_a_claims, flip_b_claims)

        best_tax = keep_tax
        best_claims = keep_claims
        single_better = best_single_tax < best_tax - tol
        best_tax = where(single_better, best_single_tax, best_tax)
        best_claims = where(single_better, best_single_claims, best_claims)
        both_better = flip_both_tax < best_tax - tol
        return where(both_better, flip_both_claims, best_claims)
