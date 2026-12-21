from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch

_FINAL_FIXED_VARS = (
    "ar_income_tax_before_refundable_credits",
    "ar_income_tax",
)
_PRE_CREDIT_UNIT_VAR = "ar_income_tax_before_non_refundable_credits_unit"
_PRE_CREDIT_JOINT_VAR = "ar_income_tax_before_non_refundable_credits_joint"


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
        if any(has_input_for_period(sim, v, period) for v in _FINAL_FIXED_VARS):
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
        pre_unit_supplied = has_input_for_period(sim, _PRE_CREDIT_UNIT_VAR, period)
        pre_joint_supplied = has_input_for_period(sim, _PRE_CREDIT_JOINT_VAR, period)
        supplied_net_ti_j = (
            tax_unit.sum(person("ar_net_taxable_income_joint", period))
            if net_ti_joint_supplied
            else None
        )
        supplied_pre_unit = (
            tax_unit(_PRE_CREDIT_UNIT_VAR, period) if pre_unit_supplied else None
        )
        supplied_pre_joint = (
            tax_unit.sum(person(_PRE_CREDIT_JOINT_VAR, period))
            if pre_joint_supplied
            else None
        )
        need_files_sep = (
            taxable_joint_supplied
            or net_ti_joint_supplied
            or pre_unit_supplied
            or pre_joint_supplied
        )

        def eval_branch(claims_mask, tag):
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
                files_sep = (
                    branch.calculate("ar_files_separately", period)
                    if need_files_sep
                    else None
                )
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
                err_pre_unit = None
                err_pre_joint = None
                if pre_unit_supplied or pre_joint_supplied:
                    pj_var = sim.tax_benefit_system.variables[_PRE_CREDIT_JOINT_VAR]
                    calc_pj = tax_unit.sum(
                        pj_var.get_formula(period)(branch.person, period, parameters)
                    )
                    if pre_joint_supplied:
                        err_pre_joint = np.abs(calc_pj - supplied_pre_joint)
                    if pre_unit_supplied:
                        from policyengine_us.variables.gov.states.ar.tax.income.ar_income_tax_helpers import (
                            ar_regular_income_tax,
                        )

                        p_main = parameters(period).gov.states.ar.tax.income.rates.main
                        ti_i = branch.calculate("ar_taxable_income_indiv", period)
                        calc_pi = tax_unit.sum(
                            max_(ar_regular_income_tax(ti_i, p_main), 0)
                        )
                        calc_pu = where(files_sep, calc_pi, calc_pj)
                        err_pre_unit = np.abs(calc_pu - supplied_pre_unit)
                return tax, files_sep, uses_li, err_net_ti, err_pre_unit, err_pre_joint
            finally:
                sim.branches.pop(branch_name, None)

        keep_res = eval_branch(has_military.copy(), "keep")
        waive_res = eval_branch(has_military & ~candidate, "waive")

        min_err_net_ti = (
            np.minimum(keep_res[3], waive_res[3]) if net_ti_joint_supplied else None
        )
        min_err_pre_unit = (
            np.minimum(keep_res[4], waive_res[4]) if pre_unit_supplied else None
        )
        min_err_pre_joint = (
            np.minimum(keep_res[5], waive_res[5]) if pre_joint_supplied else None
        )

        def score(res, is_default=False):
            tax, files_sep, uses_li, err_net_ti, err_pu, err_pj = res
            valid = np.ones_like(has_military, dtype=bool)
            if taxable_joint_supplied and not is_default:
                valid = valid & (files_sep | uses_li)
            if net_ti_joint_supplied:
                matches_net = where(
                    min_err_net_ti <= 1.0,
                    err_net_ti <= min_err_net_ti + 1e-2,
                    is_default,
                )
                valid = valid & (files_sep | matches_net)
            if pre_unit_supplied:
                matches_pu = where(
                    min_err_pre_unit <= 1.0,
                    err_pu <= min_err_pre_unit + 1e-2,
                    is_default,
                )
                valid = valid & matches_pu
            if pre_joint_supplied:
                matches_pj = where(
                    min_err_pre_joint <= 1.0,
                    err_pj <= min_err_pre_joint + 1e-2,
                    is_default,
                )
                valid = valid & (files_sep | matches_pj)
            return where(valid, tax, np.inf)

        keep_score = score(keep_res, is_default=True)
        waive_score = score(waive_res)
        waive_better = candidate & (waive_score < keep_score - 1e-3)
        return where(waive_better, False, has_military)
