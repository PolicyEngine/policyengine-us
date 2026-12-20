from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_UPSTREAM_FIXED_VARS = (
    "ar_exemptions",
    "ar_agi_indiv",
    "ar_agi_joint",
    "ar_taxable_income_indiv",
    "ar_taxable_income_joint",
    "ar_net_taxable_income_joint",
    "ar_income_tax_before_non_refundable_credits_indiv",
    "ar_income_tax_before_non_refundable_credits_joint",
    "ar_income_tax_before_non_refundable_credits_unit",
    "ar_personal_credits_base",
    "ar_personal_credits_potential",
    "ar_personal_credits",
)


class ar_claims_retirement_or_disability_benefits_exemption_person(Variable):
    value_type = bool
    entity = Person
    label = "Person claims the Arkansas retirement or disability benefits exemption"
    documentation = (
        "Whether an Arkansas head or spouse claims the $6,000 retirement or "
        "disability benefits exemption on Line 18 rather than taking the "
        "65 Special personal tax credit on Line 7A. An aged filer may choose "
        "whichever yields lower Arkansas income tax."
    )
    definition_period = YEAR
    reference = (
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=12",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=13",
    )
    defined_for = StateCode.AR

    def formula(person, period, parameters):
        p_retirement = parameters(
            period
        ).gov.states.ar.tax.income.exemptions.retirement_or_disability_benefits
        p_credits = parameters(period).gov.states.ar.tax.income.credits.personal
        sim = person.simulation

        eligible_pension = person(
            "ar_retirement_or_disability_benefits_exemption_person", period
        )
        military_retirement = person("ar_military_retirement_income_person", period)

        # If the capped exemption itself was supplied as an explicit input,
        # waiving cannot change it; infer whether a non-military exemption
        # (or pre-2018 shared exemption) was claimed from the supplied amount.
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
                return capped > military_retirement
            return capped > 0

        if p_retirement.military_retirement_fully_exempt:
            remaining_cap = max_(p_retirement.cap - military_retirement, 0)
            potential_exemption = min_(eligible_pension, remaining_cap)
        else:
            potential_exemption = min_(
                eligible_pension + military_retirement, p_retirement.cap
            )

        has_exemption = potential_exemption > 0

        # If intermediate Arkansas tax variables are overridden directly,
        # branch comparisons would not reflect the real exemption-vs-credit
        # trade-off; keep the exemption whenever eligible.
        if any(has_input_for_period(sim, v, period) for v in _UPSTREAM_FIXED_VARS):
            return has_exemption

        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        aged = person("age", period) >= p_credits.age_threshold
        in_ar = person.household("state_code", period) == StateCode.AR
        candidate = in_ar & head_or_spouse & aged & has_exemption

        if not np.any(candidate):
            return has_exemption

        is_head = person("is_tax_unit_head", period)
        slot_a = candidate & is_head
        slot_b = candidate & ~is_head
        tax_unit = person.tax_unit

        def eval_tax(claims_mask, tag):
            branch = get_override_branch(
                sim,
                f"ar_ret_exemption_{tag}",
                period,
                {
                    "ar_claims_retirement_or_disability_benefits_exemption_person": claims_mask
                },
            )
            return branch.calculate("ar_income_tax", period)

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
