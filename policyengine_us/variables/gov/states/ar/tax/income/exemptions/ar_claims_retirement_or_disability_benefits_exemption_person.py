from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_COMMON_FIXED_VARS = (
    "ar_exemptions",
    "ar_income_tax_before_non_refundable_credits_unit",
    "ar_income_tax_before_refundable_credits",
    "ar_income_tax",
)

_JOINT_FIXED_VARS = (
    "ar_agi_joint",
    "ar_taxable_income_joint",
    "ar_net_taxable_income_joint",
    "ar_income_tax_before_non_refundable_credits_joint",
)

_SEPARATE_FIXED_VARS = (
    "ar_agi_indiv",
    "ar_taxable_income_indiv",
    "ar_income_tax_before_non_refundable_credits_indiv",
)


class ar_claims_retirement_or_disability_benefits_exemption_person(Variable):
    value_type = bool
    entity = Person
    label = "Person claims the Arkansas retirement or disability benefits exemption"
    documentation = (
        "Whether an Arkansas head or spouse claims the $6,000 retirement or "
        "disability benefits exemption on Line 18 rather than waiving it to "
        "claim the 65 Special personal tax credit on Line 7A or to qualify "
        "for the Low Income Tax Tables under A.C.A. § 26-51-301(h). Filers "
        "choose whichever yields lower Arkansas income tax."
    )
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-301/",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-307/",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2017R/Public/ACT141.pdf#page=5",
        "https://www.arkleg.state.ar.us/Home/FTPDocument?path=/ACTS/2023R/Public/ACT358.pdf",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=13",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=14",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        p_retirement = parameters(
            period
        ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
        sim = person.simulation

        eligible_pension = person(
            "ar_retirement_or_disability_benefits_exemption_person", period
        )
        military_retirement = person("ar_military_retirement_income_person", period)

        # If the capped exemption itself was supplied as an explicit input,
        # waiving cannot change it; infer whether a subsection (a) exemption
        # was claimed from the supplied amount.
        if has_input_for_period(
            sim,
            "ar_capped_retirement_or_disability_benefits_exemption_person",
            period,
        ):
            capped = person(
                "ar_capped_retirement_or_disability_benefits_exemption_person",
                period,
            )
            if p_retirement.military_retirement_fully_exempt:
                if p_retirement.military_retirement_allows_remaining_cap:
                    return capped > military_retirement
                return (capped > 0) & (capped != military_retirement)
            return capped > 0

        if p_retirement.military_retirement_fully_exempt:
            if p_retirement.military_retirement_allows_remaining_cap:
                remaining_cap = max_(p_retirement.cap - military_retirement, 0)
                potential_exemption = min_(eligible_pension, remaining_cap)
            else:
                civilian_exempt = min_(eligible_pension, p_retirement.cap)
                potential_exemption = max_(civilian_exempt - military_retirement, 0)
        else:
            potential_exemption = min_(
                eligible_pension + military_retirement, p_retirement.cap
            )

        has_exemption = potential_exemption > 0

        # Scope override guards to the filing path each tax unit can use.
        tax_unit = person.tax_unit
        if any(has_input_for_period(sim, v, period) for v in _COMMON_FIXED_VARS):
            return has_exemption

        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        married_person = (filing_status == statuses.JOINT) | (
            filing_status == statuses.SEPARATE
        )
        files_sep_overridden = has_input_for_period(sim, "ar_files_separately", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        # Per AR1000F Box 4 and ar_files_separately, a couple with a spouse
        # having negative total income (gross income less exemptions) must file
        # jointly. Compute the non-optional exemptions (excluding the optional
        # subsection (a) retirement exemption) to avoid a circular dependency:
        # if a spouse is still negative even after waiving any optional
        # exemption, the separate path is unreachable under every choice.
        always_exempt = (
            person("us_govt_interest_person", period)
            + person("ar_other_subtractions", period)
            + where(
                p_retirement.military_retirement_fully_exempt,
                military_retirement,
                0,
            )
        )
        max_possible_total_income = (
            person("ar_gross_income_indiv", period) - always_exempt
        )
        spouse_has_loss = tax_unit.any(head_or_spouse & (max_possible_total_income < 0))
        if files_sep_overridden:
            forced_sep = tax_unit("ar_files_separately", period)
            can_use_joint_person = ~forced_sep
            can_use_sep_person = forced_sep
        else:
            can_use_joint_person = np.ones_like(married_person, dtype=bool)
            can_use_sep_person = married_person & ~spouse_has_loss

        blocked_person = np.zeros_like(married_person, dtype=bool)
        if any(has_input_for_period(sim, v, period) for v in _JOINT_FIXED_VARS):
            blocked_person = blocked_person | can_use_joint_person
        # An infinite ar_low_income_tax_joint input merely records that the
        # low-income table does not apply; preserve regular-table optimization
        # unless a finite low-income tax amount was explicitly fixed.
        if has_input_for_period(sim, "ar_low_income_tax_joint", period):
            has_finite_low = np.isfinite(
                tax_unit.sum(person("ar_low_income_tax_joint", period))
            )
            blocked_person = blocked_person | (can_use_joint_person & has_finite_low)
        if any(has_input_for_period(sim, v, period) for v in _SEPARATE_FIXED_VARS):
            blocked_person = blocked_person | can_use_sep_person
        in_ar = person.household("state_code", period) == StateCode.AR
        candidate = in_ar & head_or_spouse & has_exemption & ~blocked_person

        if not np.any(candidate):
            return has_exemption

        is_head = person("is_tax_unit_head", period)
        slot_a = candidate & is_head
        slot_b = candidate & ~is_head

        def eval_tax(claims_mask, tag):
            # Allocate a fresh temporary branch name that cannot collide with
            # the caller branch, any ancestor branch, or any child branch.
            reserved = set(sim._get_visible_branch_names()) | set(sim.branches)
            suffix = 0
            branch_name = f"__ar_ret_opt_{tag}"
            while branch_name in reserved:
                suffix += 1
                branch_name = f"__ar_ret_opt_{tag}_{suffix}"
            branch = get_override_branch(
                sim,
                branch_name,
                period,
                {
                    "ar_claims_retirement_or_disability_benefits_exemption_person": claims_mask
                },
                inherit_calculated=False,
            )
            try:
                return branch.calculate("ar_income_tax", period)
            finally:
                sim.branches.pop(branch_name, None)

        # Evaluate keeping the exemption first so ties keep the exemption.
        best_claims = has_exemption.copy()
        best_tax = eval_tax(best_claims, "keep_both")

        # Tolerance avoids float32 rounding jitter flipping ties.
        tol = 1e-3

        choices = []
        if np.any(slot_a):
            choices.append(("waive_head", has_exemption & ~slot_a))
        if np.any(slot_b):
            choices.append(("waive_spouse", has_exemption & ~slot_b))
        if np.any(tax_unit.any(slot_a) & tax_unit.any(slot_b)):
            choices.append(("waive_both", has_exemption & ~(slot_a | slot_b)))

        for tag, choice_claims in choices:
            tax = eval_tax(choice_claims, tag)
            better_tu = tax < best_tax - tol
            if np.any(better_tu):
                best_tax = where(better_tu, tax, best_tax)
                better_person = tax_unit.project(better_tu)
                best_claims = where(better_person, choice_claims, best_claims)

        return best_claims
