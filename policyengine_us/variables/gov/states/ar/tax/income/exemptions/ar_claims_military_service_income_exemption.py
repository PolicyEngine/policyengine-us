from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_COMMON_FIXED_VARS = (
    "ar_income_tax_before_non_refundable_credits_unit",
    "ar_income_tax_before_refundable_credits",
    "ar_income_tax",
)

_JOINT_FIXED_VARS = ("ar_income_tax_before_non_refundable_credits_joint",)


class ar_claims_military_service_income_exemption(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Tax unit claims the Arkansas active-duty military pay exemption"
    documentation = (
        "Whether an Arkansas tax unit claims the active-duty military service "
        "pay exclusion under A.C.A. § 26-51-306 rather than waiving it and "
        "including military service income in Arkansas AGI to qualify for the "
        "Low Income Tax Tables under A.C.A. § 26-51-301(h) and AR1000F Line "
        "26. Filers choose whichever yields lower Arkansas income tax."
    )
    definition_period = YEAR
    reference = (
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-301/",
        "https://law.justia.com/codes/arkansas/title-26/subtitle-5/chapter-51/subchapter-3/section-26-51-306/",
        "https://www.dfa.arkansas.gov/wp-content/uploads/2025_AR1000F_and_AR1000NR_Instructions.pdf#page=14",
    )
    defined_for = StateCode.AR

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        is_dependent = person("is_tax_unit_dependent", period)
        mil_non_dep = where(is_dependent, 0, person("military_service_income", period))
        has_military = tax_unit.any(mil_non_dep > 0)
        if not np.any(has_military):
            return has_military

        sim = tax_unit.simulation
        # If ar_agi_joint was supplied directly, infer whether the supplied AGI
        # already includes the non-dependent military pay (i.e. waived).
        if has_input_for_period(sim, "ar_agi_joint", period):
            supplied_agi = tax_unit.sum(person("ar_agi_joint", period))
            gross_non_dep = where(
                is_dependent, 0, person("ar_gross_income_joint", period)
            )
            exempt_non_dep = where(is_dependent, 0, person("ar_exemptions", period))
            unwaived_agi = tax_unit.sum(gross_non_dep - exempt_non_dep)
            waived_agi = tax_unit.sum(gross_non_dep + mil_non_dep - exempt_non_dep)
            already_waived = (waived_agi > unwaived_agi + 1e-2) & (
                np.abs(supplied_agi - waived_agi) < np.abs(supplied_agi - unwaived_agi)
            )
            return has_military & ~already_waived

        blocked = np.zeros_like(has_military, dtype=bool)
        if any(
            has_input_for_period(sim, v, period)
            for v in (_COMMON_FIXED_VARS + _JOINT_FIXED_VARS)
        ):
            blocked = np.ones_like(has_military, dtype=bool)
        if has_input_for_period(sim, "ar_files_separately", period):
            blocked = blocked | tax_unit("ar_files_separately", period)

        in_ar = tax_unit.household("state_code", period) == StateCode.AR
        candidate = in_ar & has_military & ~blocked
        if not np.any(candidate):
            return has_military

        taxable_joint_supplied = has_input_for_period(
            sim, "ar_taxable_income_joint", period
        )
        net_ti_joint_supplied = has_input_for_period(
            sim, "ar_net_taxable_income_joint", period
        )
        supplied_net_ti_j = (
            tax_unit.sum(person("ar_net_taxable_income_joint", period))
            if net_ti_joint_supplied
            else None
        )

        def eval_tax(claims_mask, tag):
            reserved = set(sim._get_visible_branch_names()) | set(sim.branches)
            suffix = 0
            branch_name = f"__ar_mil_opt_{tag}"
            while branch_name in reserved:
                suffix += 1
                branch_name = f"__ar_mil_opt_{tag}_{suffix}"
            branch = get_override_branch(
                sim,
                branch_name,
                period,
                {"ar_claims_military_service_income_exemption": claims_mask},
                inherit_calculated=False,
            )
            try:
                tax = branch.calculate("ar_income_tax", period)
                uses_li = (
                    branch.calculate("ar_uses_low_income_tax_tables", period)
                    if (taxable_joint_supplied or net_ti_joint_supplied)
                    else None
                )
                if net_ti_joint_supplied:
                    b_agi_j = branch.calculate("ar_agi_joint", period)
                    b_ded_j = branch.calculate("ar_deduction_joint", period)
                    calc_net_ti = where(
                        uses_li,
                        max_(tax_unit.sum(b_agi_j), 0),
                        max_(tax_unit.sum(b_agi_j) - tax_unit.sum(b_ded_j), 0),
                    )
                    err_net_ti = np.abs(calc_net_ti - supplied_net_ti_j)
                else:
                    err_net_ti = None
                return tax, uses_li, err_net_ti
            finally:
                sim.branches.pop(branch_name, None)

        tax_keep, _, err_keep = eval_tax(has_military.copy(), "keep")
        tax_waive, waive_uses_li, err_waive = eval_tax(
            has_military & ~candidate, "waive"
        )
        waive_allowed = waive_uses_li if taxable_joint_supplied else True
        if net_ti_joint_supplied:
            min_err = np.minimum(err_keep, err_waive)
            waive_matches_net_ti = where(
                min_err <= 1.0, err_waive <= min_err + 1e-2, False
            )
            waive_allowed = waive_allowed & waive_matches_net_ti
        waive_better = candidate & waive_allowed & (tax_waive < tax_keep - 1e-3)
        return where(waive_better, False, has_military)
