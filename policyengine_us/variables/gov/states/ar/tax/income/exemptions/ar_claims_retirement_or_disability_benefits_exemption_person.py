from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_COMMON_FIXED_VARS = (
    "ar_income_tax_before_non_refundable_credits_unit",
    "ar_income_tax_before_refundable_credits",
    "ar_income_tax",
)

_JOINT_FIXED_VARS = (
    "ar_taxable_income_joint",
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

        # Non-retirement exemptions/adjustments in ar_exemptions.
        non_retirement_exempt = person("us_govt_interest_person", period) + person(
            "ar_other_subtractions", period
        )
        # Always-exempt components of ar_exemptions (excluding the optional
        # subsection (a) retirement exemption).
        always_exempt = non_retirement_exempt + where(
            p_retirement.military_retirement_fully_exempt,
            military_retirement,
            0,
        )

        # If ar_exemptions was supplied directly, infer whether the supplied
        # total includes the optional subsection (a) retirement exemption
        # rather than assuming it was claimed (e.g. ar_exemptions=0 means waived).
        if has_input_for_period(sim, "ar_exemptions", period):
            supplied_exempt = person("ar_exemptions", period)
            if (
                p_retirement.military_retirement_fully_exempt
                and not p_retirement.military_retirement_allows_remaining_cap
            ):
                # Under 2018-2022 Act 141 §3, filers chose between military
                # retirement and the $6,000 civilian exemption; military
                # retirement was not mandatory when civilian was elected instead.
                supplied_ret = supplied_exempt - non_retirement_exempt
                return (
                    (eligible_pension > 0)
                    & (supplied_ret > 1e-3)
                    & (np.abs(supplied_ret - military_retirement) > 1e-3)
                )
            return has_exemption & (supplied_exempt > always_exempt + 1e-3)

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
        # having negative total income (Line 23: gross income less Line 10/18
        # exemptions, before Line 24 ar_other_subtractions adjustments) must
        # file jointly.
        line_23_always_exempt = always_exempt - person("ar_other_subtractions", period)
        max_possible_total_income = (
            person("ar_gross_income_indiv", period) - line_23_always_exempt
        )
        spouse_has_loss = tax_unit.any(head_or_spouse & (max_possible_total_income < 0))
        if files_sep_overridden:
            forced_sep = tax_unit("ar_files_separately", period)
            can_use_joint_person = ~forced_sep
            can_use_sep_person = forced_sep
        else:
            can_use_joint_person = np.ones_like(married_person, dtype=bool)
            can_use_sep_person = married_person & ~spouse_has_loss

        # If ar_agi_joint was supplied directly, infer whether the supplied AGI
        # already reflects a waived retirement exemption (e.g. to qualify for
        # the Low Income Tax Tables or 65 Special).
        default_claims = has_exemption
        agi_joint_supplied = has_input_for_period(sim, "ar_agi_joint", period)
        if agi_joint_supplied:
            supplied_agi = person("ar_agi_joint", period)
            gross_j = person("ar_gross_income_joint", period)
            mil_pay = max_(person("military_service_income", period), 0)
            waived_agi = gross_j - always_exempt
            unwaived_agi = gross_j - (always_exempt + potential_exemption)
            err_waived = min_(
                np.abs(supplied_agi - waived_agi),
                np.abs(supplied_agi - (waived_agi + mil_pay)),
            )
            err_unwaived = min_(
                np.abs(supplied_agi - unwaived_agi),
                np.abs(supplied_agi - (unwaived_agi + mil_pay)),
            )
            already_waived_agi = (
                can_use_joint_person
                & has_exemption
                & (err_waived + 1e-3 < err_unwaived)
            )
            default_claims = default_claims & ~already_waived_agi

        # If ar_personal_credits_base was supplied directly and includes the
        # 65 Special credit for aged filers, those filers must waive the
        # retirement exemption (AR1000F Line 7A).
        forced_waive_65_special = np.zeros_like(married_person, dtype=bool)
        if has_input_for_period(sim, "ar_personal_credits_base", period):
            p_pc = parameters(period).gov.states.ar.tax.income.credits.personal
            aged = person("age", period) >= p_pc.age_threshold
            blind = person("is_blind", period)
            deaf = person("is_deaf", period)
            fs_extra = (filing_status == statuses.SURVIVING_SPOUSE) | (
                filing_status == statuses.HEAD_OF_HOUSEHOLD
            )
            count_no_special = tax_unit.sum(
                head_or_spouse
                * (1 + aged.astype(int) + blind.astype(int) + deaf.astype(int))
            ) + fs_extra.astype(int)
            base_no_special = count_no_special * p_pc.amount.base
            supplied_pc = tax_unit("ar_personal_credits_base", period)
            extra_credits = np.round(
                max_(supplied_pc - base_no_special, 0) / max_(p_pc.amount.base, 1)
            )
            aged_no_exemption = tax_unit.sum(head_or_spouse & aged & ~has_exemption)
            forced_waive_65_special = (
                head_or_spouse
                & aged
                & has_exemption
                & (extra_credits > aged_no_exemption)
            )
            default_claims = default_claims & ~forced_waive_65_special

        blocked_person = forced_waive_65_special.copy()
        if agi_joint_supplied or any(
            has_input_for_period(sim, v, period) for v in _JOINT_FIXED_VARS
        ):
            blocked_person = blocked_person | can_use_joint_person
        if any(has_input_for_period(sim, v, period) for v in _SEPARATE_FIXED_VARS):
            blocked_person = blocked_person | can_use_sep_person
        in_ar = person.household("state_code", period) == StateCode.AR
        candidate = in_ar & head_or_spouse & has_exemption & ~blocked_person

        if not np.any(candidate):
            return default_claims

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
        best_claims = default_claims.copy()
        best_tax = eval_tax(best_claims, "keep_both")

        # Tolerance avoids float32 rounding jitter flipping ties.
        tol = 1e-3

        choices = []
        if np.any(slot_a):
            choices.append(("waive_head", default_claims & ~slot_a))
        if np.any(slot_b):
            choices.append(("waive_spouse", default_claims & ~slot_b))
        if np.any(tax_unit.any(slot_a) & tax_unit.any(slot_b)):
            choices.append(("waive_both", default_claims & ~(slot_a | slot_b)))

        for tag, choice_claims in choices:
            tax = eval_tax(choice_claims, tag)
            better_tu = tax < best_tax - tol
            if np.any(better_tu):
                best_tax = where(better_tu, tax, best_tax)
                better_person = tax_unit.project(better_tu)
                best_claims = where(better_person, choice_claims, best_claims)

        return best_claims
