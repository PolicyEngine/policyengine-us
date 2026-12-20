from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_COMMON_FIXED_VARS = (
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
        has_military = tax_unit.any(
            ~is_dependent & (person("military_service_income", period) > 0)
        )
        if not np.any(has_military):
            return has_military

        sim = tax_unit.simulation
        blocked = np.zeros_like(has_military, dtype=bool)
        if any(
            has_input_for_period(sim, v, period)
            for v in (_COMMON_FIXED_VARS + _JOINT_FIXED_VARS)
        ):
            blocked = np.ones_like(has_military, dtype=bool)
        if has_input_for_period(sim, "ar_low_income_tax_joint", period):
            has_finite_low = np.isfinite(
                tax_unit.sum(person("ar_low_income_tax_joint", period))
            )
            blocked = blocked | has_finite_low
        if has_input_for_period(sim, "ar_files_separately", period):
            blocked = blocked | tax_unit("ar_files_separately", period)

        in_ar = tax_unit.household("state_code", period) == StateCode.AR
        candidate = in_ar & has_military & ~blocked
        if not np.any(candidate):
            return has_military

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
                return branch.calculate("ar_income_tax", period)
            finally:
                sim.branches.pop(branch_name, None)

        tax_keep = eval_tax(has_military.copy(), "keep")
        tax_waive = eval_tax(has_military & ~candidate, "waive")
        waive_better = candidate & (tax_waive < tax_keep - 1e-3)
        return where(waive_better, False, has_military)
