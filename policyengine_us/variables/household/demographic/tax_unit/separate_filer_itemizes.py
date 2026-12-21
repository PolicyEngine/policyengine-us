from policyengine_core.holders.helpers import get_stored_input
from policyengine_core.periods import YEAR, period as as_period
from policyengine_core.simulations.simulation import _latest_input_key
from policyengine_us.model_api import *
from policyengine_us.tools.general import _sim_input_state
from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
    _is_linked_marital_pair,
    _is_variable_abolished_or_disabled,
    _tax_unit_explicit_input_mask,
)
from policyengine_us.variables.gov.states.ny.tax.income.taxable_income.deductions.itemized.ny_itemizes import (
    _unique_ny_branch_name,
    release_ny_itemization_branch,
)


def _is_valid_claim_of_right_branch(simulation, period):
    """Return True if ``simulation`` is an active § 1341 comparison branch."""
    return bool(
        getattr(simulation, "_is_claim_of_right_branch", False)
        and getattr(simulation, "_claim_of_right_self_id", None) == id(simulation)
        and getattr(simulation, "parent_branch", None) is not None
        and getattr(simulation, "_claim_of_right_parent_id", None)
        == id(simulation.parent_branch)
        and getattr(simulation, "_claim_of_right_period", None) == as_period(period)
        and getattr(simulation, "_claim_of_right_state", None)
        == _sim_input_state(simulation)
    )


def _is_tax_unit_itemizes_reformed(simulation, period):
    """Return True if ``tax_unit_itemizes`` is abolished, disabled, or reformed."""
    if _is_variable_abolished_or_disabled(simulation, period, "tax_unit_itemizes"):
        return True
    tui_var = simulation.tax_benefit_system.variables.get("tax_unit_itemizes")
    if tui_var is None:
        return True
    if (
        getattr(tui_var, "adds", None)
        or getattr(tui_var, "subtracts", None)
        or getattr(tui_var, "calculate_output", None) is not None
    ):
        return True
    active_f = tui_var.get_formula(period)
    if active_f is None:
        return True
    from policyengine_us.variables.gov.irs.income.taxable_income.deductions.tax_unit_itemizes import (
        tax_unit_itemizes as _base_tui_cls,
    )

    if (
        getattr(tui_var, "defined_for", None)
        != getattr(_base_tui_cls, "defined_for", None)
        or getattr(tui_var, "default_value", False)
        != getattr(_base_tui_cls, "default_value", False)
        or getattr(tui_var, "end", None) != getattr(_base_tui_cls, "end", None)
    ):
        return True

    base_f = getattr(_base_tui_cls, "formula", None)
    active_code = getattr(active_f, "__code__", None)
    base_code = getattr(base_f, "__code__", None)
    if active_code is None or base_code is None:
        return True
    return (
        active_code.co_code != base_code.co_code
        or active_code.co_names != base_code.co_names
        or active_code.co_varnames != base_code.co_varnames
        or active_code.co_consts != base_code.co_consts
    )


def _linked_hoh_spouse_itemizes(tax_unit, period):
    """Return (asym_sep_tu, asym_hoh_tu, hoh_spouse_itemizes) for MFS filers
    with a linked head-of-household spouse (IRC § 63(c)(6)(A); CCA 200030023)."""
    zeros = np.zeros(tax_unit.count, dtype=bool)
    filing_status = tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    hoh = filing_status == filing_status.possible_values.HEAD_OF_HOUSEHOLD
    if not (separate.any() and hoh.any()):
        return zeros, zeros, zeros
    person = tax_unit.members
    head = person("is_tax_unit_head", period)
    separate_head = head & tax_unit.project(separate)
    hoh_head = head & tax_unit.project(hoh)
    marital_unit = person.marital_unit
    asym_pair = (
        _is_linked_marital_pair(person)
        & (marital_unit.sum(separate_head) == 1)
        & (marital_unit.sum(hoh_head) == 1)
    )
    asym_sep_head = separate_head & asym_pair
    if not asym_sep_head.any():
        return zeros, zeros, zeros
    asym_hoh_head = hoh_head & asym_pair
    asym_sep_tu = tax_unit.any(asym_sep_head)
    asym_hoh_tu = tax_unit.any(asym_hoh_head)
    simulation = tax_unit.simulation
    if _is_variable_abolished_or_disabled(simulation, period, "tax_unit_itemizes"):
        return asym_sep_tu, asym_hoh_tu, zeros
    exp_tui, val_tui = _explicit_bool_input(tax_unit, "tax_unit_itemizes", period)
    if (asym_hoh_tu & ~exp_tui).any():
        probe_name = _unique_ny_branch_name(simulation, "__fed_hoh_item")
        probe = None
        try:
            probe = get_override_branch(
                simulation,
                probe_name,
                period,
                {"separate_filer_itemizes": np.zeros(tax_unit.count, dtype=bool)},
            )
            probe._is_fed_hoh_probe = True
            computed_tui = np.asarray(
                probe.calculate("tax_unit_itemizes", period), dtype=bool
            )
        finally:
            release_ny_itemization_branch(simulation, probe_name, probe)
        hoh_item_tu = where(exp_tui, val_tui, computed_tui)
    else:
        hoh_item_tu = val_tui
    hoh_item_head = asym_hoh_head & tax_unit.project(hoh_item_tu)
    spouse_itemizes = tax_unit.any(asym_sep_head & marital_unit.any(hoh_item_head))
    return asym_sep_tu, asym_hoh_tu, spouse_itemizes


def _linked_mfs_heads(tax_unit, period):
    """Return per-person mask of heads in linked 2-spouse MFS marital pairs."""
    filing_status = tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    if not separate.any():
        return np.zeros(tax_unit.members.count, dtype=bool)
    person = tax_unit.members
    head = person("is_tax_unit_head", period)
    separate_head = head & tax_unit.project(separate)
    marital_unit = person.marital_unit
    return (
        separate_head
        & _is_linked_marital_pair(person)
        & (marital_unit.sum(separate_head) == 2)
    )


def _carried_over_separate_filer_itemizes(tax_unit, period):
    """Carry over prior-year stored separate_filer_itemizes inputs matching Core,
    masking each period by explicit-input provenance and honoring reformed
    ``default_value``, ``defined_for``, and ``calculate_output``."""
    simulation = tax_unit.simulation
    count = tax_unit.count
    tbs = getattr(simulation, "tax_benefit_system", None)
    sfi_var = tbs.variables.get("separate_filer_itemizes") if tbs is not None else None
    default_val = bool(getattr(sfi_var, "default_value", False))
    base_default = np.full(count, default_val, dtype=bool)
    if sfi_var is not None and getattr(sfi_var, "calculate_output", None) is not None:
        return base_default
    if tbs is not None and not getattr(tbs, "auto_carry_over_input_variables", True):
        return base_default
    holder = simulation.get_holder("separate_filer_itemizes")
    if holder is None:
        return base_default
    target = as_period(period)
    visible = (
        simulation._get_visible_branch_names()
        if hasattr(simulation, "_get_visible_branch_names")
        else (getattr(simulation, "branch_name", "default"),)
    )
    period_arrays = {}
    for bn in reversed(visible):
        try:
            in_periods = holder.get_input_periods(bn)
        except Exception:
            in_periods = ()
        for p_in in in_periods:
            if p_in.start <= target.start:
                arr = holder.get_array(p_in, bn)
                if arr is not None and len(arr) == count:
                    period_arrays[p_in] = np.asarray(arr, dtype=bool)
    if not period_arrays:
        return base_default
    carried = base_default.copy()
    for p_in in sorted(period_arrays, key=lambda p: _latest_input_key(p, YEAR)):
        exp_p = _tax_unit_explicit_input_mask(tax_unit, "separate_filer_itemizes", p_in)
        if exp_p.any():
            carried = np.where(exp_p, period_arrays[p_in], carried)
    defined_for = getattr(sfi_var, "defined_for", None)
    if defined_for is not None:
        elig = (
            np.asarray(
                simulation.calculate(defined_for, period, map_to=sfi_var.entity.key),
                dtype=float,
            )
            > 0
        )
        carried = np.where(elig, carried, default_val)
    return carried


def _explicit_bool_input(tax_unit, variable_name, period):
    """Return (explicit_mask, explicit_values) for a TaxUnit boolean variable."""
    simulation = tax_unit.simulation
    if variable_name == "separate_filer_itemizes" and getattr(
        simulation, "_is_fed_hoh_probe", False
    ):
        zeros = np.zeros(tax_unit.count, dtype=bool)
        return zeros, zeros
    if _is_variable_abolished_or_disabled(simulation, period, variable_name):
        zeros = np.zeros(tax_unit.count, dtype=bool)
        return zeros, zeros
    exp_mask = _tax_unit_explicit_input_mask(tax_unit, variable_name, period)
    if not exp_mask.any():
        zeros = np.zeros(tax_unit.count, dtype=bool)
        return zeros, zeros
    holder = simulation.get_holder(variable_name)
    stored = None
    if holder is not None:
        visible = (
            simulation._get_visible_branch_names()
            if hasattr(simulation, "_get_visible_branch_names")
            else (getattr(simulation, "branch_name", "default"),)
        )
        for bn in visible:
            stored = get_stored_input(holder, period, bn)
            if stored is not None:
                break
    if stored is None or len(stored) != tax_unit.count:
        zeros = np.zeros(tax_unit.count, dtype=bool)
        return zeros, zeros
    return exp_mask, np.asarray(stored, dtype=bool)


def _pair_itemization_tax_and_deductions(
    branch,
    period,
    parameters,
    colorado,
    maryland,
    *,
    need_tax=True,
    supplied_tax=None,
):
    """Return (tax, deductions) per tax unit in an itemization comparison branch."""
    p = parameters(period).gov.irs
    if need_tax:
        tax = (
            supplied_tax
            if supplied_tax is not None
            else branch.calculate("income_tax", period)
        )
        if period.start.year >= 2022 and colorado.any():
            tax = tax + where(colorado, branch.calculate("co_income_tax", period), 0)
        if period.start.year >= 2021 and maryland.any():
            md_tax = (
                branch.calculate("md_income_tax", period)
                + branch.calculate(
                    "md_local_income_tax_before_refundable_credits", period
                )
                - branch.calculate("md_montgomery_eitc", period)
            )
            tax = tax + where(maryland, md_tax, 0)
    else:
        tax = None
    if "charitable_contributions_ald" in p.ald.deductions:
        itemizes_val = bool(branch.calculate("tax_unit_itemizes", period)[0])
        if itemizes_val:
            ded = branch.calculate("taxable_income_deductions_if_itemizing", period)
        else:
            ded = branch.calculate("taxable_income_deductions_if_not_itemizing", period)
    else:
        itemizes_val = bool(branch.calculate("tax_unit_itemizes", period)[0])
        if itemizes_val:
            ded = branch.calculate("itemized_taxable_income_deductions", period)
        else:
            ded = branch.calculate("standard_deduction", period) + branch.calculate(
                "charitable_deduction_for_non_itemizers", period
            )
    return tax, ded


def _linked_mfs_pair_itemizes(tax_unit, period, parameters, linked_heads):
    """Choose the permissible IRC § 63(c)(6)(A) joint itemization outcome for linked MFS pairs."""
    simulation = tax_unit.simulation
    if _is_valid_claim_of_right_branch(simulation, period):
        return simulation.parent_branch.calculate("separate_filer_itemizes", period)
    marital_unit = tax_unit.members.marital_unit
    in_linked_pair = tax_unit.any(linked_heads)

    exp_sfi, val_sfi = _explicit_bool_input(tax_unit, "separate_filer_itemizes", period)
    exp_tui, val_tui = _explicit_bool_input(tax_unit, "tax_unit_itemizes", period)
    forces_item_unit = (exp_sfi & val_sfi) | (exp_tui & val_tui)
    forces_std_unit = (exp_tui & ~val_tui) | (exp_sfi & ~val_sfi)

    pair_forces_item = marital_unit.any(
        linked_heads & tax_unit.project(forces_item_unit)
    )
    pair_forces_std = (~pair_forces_item) & marital_unit.any(
        linked_heads & tax_unit.project(forces_std_unit)
    )
    pair_auto = linked_heads & ~pair_forces_item & ~pair_forces_std

    auto_itemizes_tu = np.zeros(tax_unit.count, dtype=bool)
    if pair_auto.any():
        carried = _carried_over_separate_filer_itemizes(tax_unit, period)
        base_sfi_item = where(in_linked_pair, True, carried)
        base_sfi_std = where(in_linked_pair, False, carried)
        colorado_state = (
            tax_unit.household("state_code", period) == StateCode.CO
            if period.start.year >= 2022
            else np.zeros(tax_unit.count, dtype=bool)
        )
        maryland = tax_unit.household("state_code", period) == StateCode.MD
        item_name = _unique_ny_branch_name(simulation, "__fed_mfs_item")
        std_name = _unique_ny_branch_name(simulation, "__fed_mfs_std")
        b_item = None
        b_std = None
        need_tax = bool(
            parameters(period).gov.simulation.branch_to_determine_itemization
        )
        sfi_var_opt = getattr(
            getattr(simulation, "tax_benefit_system", None), "variables", {}
        ).get("separate_filer_itemizes")
        sfi_has_active_formula = sfi_var_opt is not None and bool(
            sfi_var_opt.get_formula(period) is not None
            or getattr(sfi_var_opt, "adds", None)
            or getattr(sfi_var_opt, "subtracts", None)
            or getattr(sfi_var_opt, "calculate_output", None) is not None
        )
        item_overrides = {"tax_unit_itemizes": np.ones(tax_unit.count, dtype=bool)}
        std_overrides = {"tax_unit_itemizes": np.zeros(tax_unit.count, dtype=bool)}
        if not sfi_has_active_formula:
            item_overrides["separate_filer_itemizes"] = base_sfi_item
            std_overrides["separate_filer_itemizes"] = base_sfi_std
        from policyengine_us.tools.general import has_input_for_period

        supplied_item_tax = (
            simulation.calculate("tax_liability_if_itemizing", period)
            if need_tax
            and has_input_for_period(simulation, "tax_liability_if_itemizing", period)
            else None
        )
        supplied_std_tax = (
            simulation.calculate("tax_liability_if_not_itemizing", period)
            if need_tax
            and has_input_for_period(
                simulation, "tax_liability_if_not_itemizing", period
            )
            else None
        )
        try:
            b_item = get_override_branch(
                simulation,
                item_name,
                period,
                item_overrides,
            )
            b_std = get_override_branch(
                simulation,
                std_name,
                period,
                std_overrides,
            )
            if need_tax and colorado_state.any():
                colorado = (
                    colorado_state
                    & (b_std.calculate("basic_standard_deduction", period) > 0)
                    & ~tax_unit("head_or_spouse_is_dependent_elsewhere", period)
                )
            else:
                colorado = np.zeros(tax_unit.count, dtype=bool)
            item_tax, item_ded = _pair_itemization_tax_and_deductions(
                b_item,
                period,
                parameters,
                colorado,
                maryland,
                need_tax=need_tax,
                supplied_tax=supplied_item_tax,
            )
            std_tax, std_ded = _pair_itemization_tax_and_deductions(
                b_std,
                period,
                parameters,
                colorado,
                maryland,
                need_tax=need_tax,
                supplied_tax=supplied_std_tax,
            )
            if (
                "charitable_contributions_ald"
                in parameters(period).gov.irs.ald.deductions
            ):
                agi_reduction = b_item.calculate(
                    "adjusted_gross_income", period
                ) - b_std.calculate("adjusted_gross_income", period)
                std_ded = std_ded + agi_reduction
        finally:
            release_ny_itemization_branch(simulation, item_name, b_item)
            release_ny_itemization_branch(simulation, std_name, b_std)

        pair_item_ded = marital_unit.sum(
            where(linked_heads, tax_unit.project(item_ded), 0)
        )
        pair_std_ded = marital_unit.sum(
            where(linked_heads, tax_unit.project(std_ded), 0)
        )
        if parameters(period).gov.simulation.branch_to_determine_itemization:
            pair_item_tax = marital_unit.sum(
                where(linked_heads, tax_unit.project(item_tax), 0)
            )
            pair_std_tax = marital_unit.sum(
                where(linked_heads, tax_unit.project(std_tax), 0)
            )
            tied = np.abs(pair_item_tax - pair_std_tax) <= 0.01
            auto_head = where(
                tied, pair_item_ded > pair_std_ded, pair_item_tax < pair_std_tax
            )
        else:
            auto_head = pair_item_ded > pair_std_ded
        auto_itemizes_tu = tax_unit.any(linked_heads & auto_head)

    return tax_unit.any(
        linked_heads
        & (pair_forces_item | (pair_auto & tax_unit.project(auto_itemizes_tu)))
    )


def compute_effective_separate_filer_itemizes(
    tax_unit, period, parameters, *, raw_result=None, explicit_mask=None
):
    """Compute effective IRC § 63(c)(6)(A) spouse itemization while keeping
    ``separate_filer_itemizes`` a pure structural input variable for export."""
    simulation = tax_unit.simulation
    if getattr(simulation, "_is_fed_hoh_probe", False):
        if raw_result is not None:
            return np.asarray(raw_result, dtype=bool)
        return np.zeros(tax_unit.count, dtype=bool)

    if _is_valid_claim_of_right_branch(simulation, period):
        return np.asarray(
            simulation.parent_branch.calculate("separate_filer_itemizes", period),
            dtype=bool,
        )

    linked_heads = _linked_mfs_heads(tax_unit, period)
    in_linked_pair = tax_unit.any(linked_heads)

    if (
        getattr(simulation, "_is_fed_itemization_branch", False)
        and getattr(simulation, "_fed_itemization_self_id", None) == id(simulation)
        and getattr(simulation, "parent_branch", None) is not None
        and getattr(simulation, "_fed_itemization_parent_id", None)
        == id(simulation.parent_branch)
        and getattr(simulation, "_fed_itemization_period", None) == as_period(period)
        and getattr(simulation, "_fed_itemization_state", None)
        == _sim_input_state(simulation)
    ):
        parent = simulation.parent_branch
        choice = bool(getattr(simulation, "_fed_itemization_choice", False))
        if choice and _is_variable_abolished_or_disabled(
            simulation, period, "tax_unit_itemizes"
        ):
            choice = False
        if not in_linked_pair.any():
            return np.asarray(
                parent.calculate("separate_filer_itemizes", period), dtype=bool
            )
        exp_sfi, val_sfi = _explicit_bool_input(
            parent.tax_unit, "separate_filer_itemizes", period
        )
        marital_unit = tax_unit.members.marital_unit
        pair_exp_true = tax_unit.any(
            linked_heads
            & marital_unit.any(linked_heads & tax_unit.project(exp_sfi & val_sfi))
        )
        linked_val = pair_exp_true | np.full(tax_unit.count, choice, dtype=bool)
        sfi_var_br = getattr(
            getattr(simulation, "tax_benefit_system", None), "variables", {}
        ).get("separate_filer_itemizes")
        sfi_def_for_br = getattr(sfi_var_br, "defined_for", None)
        sfi_def_br = bool(getattr(sfi_var_br, "default_value", False))
        if sfi_def_for_br is not None:
            sfi_elig_br = (
                np.asarray(
                    simulation.calculate(
                        sfi_def_for_br, period, map_to=sfi_var_br.entity.key
                    ),
                    dtype=float,
                )
                > 0
            )
            linked_val = where(exp_sfi | sfi_elig_br, linked_val, sfi_def_br)
        if in_linked_pair.all():
            return linked_val
        parent_val = np.asarray(
            parent.calculate("separate_filer_itemizes", period), dtype=bool
        )
        return where(in_linked_pair, linked_val, parent_val)

    carried = _carried_over_separate_filer_itemizes(tax_unit, period)
    if explicit_mask is not None and raw_result is not None:
        exp_sfi_cur = np.asarray(explicit_mask, dtype=bool)
        val_sfi_cur = np.asarray(raw_result, dtype=bool)
        base_val = where(exp_sfi_cur, val_sfi_cur, carried)
    else:
        exp_sfi_cur, val_sfi_cur = _explicit_bool_input(
            tax_unit, "separate_filer_itemizes", period
        )
        base_val = where(exp_sfi_cur, val_sfi_cur, carried)

    asym_sep_tu, asym_hoh_tu, hoh_spouse_itemizes = _linked_hoh_spouse_itemizes(
        tax_unit, period
    )
    if asym_sep_tu.any():
        # IRC § 63(c)(6)(A) & (e)(1): itemization is a taxable-year election,
        # so when the linked HOH spouse is modeled in the current year, do not
        # let a prior-year carryover override either spouse's current-year status
        # (CCA 200030023 preserves the HOH spouse's standard deduction).
        asym_val = where(
            exp_sfi_cur, val_sfi_cur | hoh_spouse_itemizes, hoh_spouse_itemizes
        )
        base_val = where(asym_sep_tu, asym_val, base_val)
    if asym_hoh_tu.any():
        hoh_val = where(exp_sfi_cur, val_sfi_cur, False)
        base_val = where(asym_hoh_tu, hoh_val, base_val)

    sfi_var = getattr(simulation, "tax_benefit_system", None)
    sfi_var = (
        sfi_var.variables.get("separate_filer_itemizes")
        if sfi_var is not None
        else None
    )
    sfi_defined_for = getattr(sfi_var, "defined_for", None)
    sfi_default = bool(getattr(sfi_var, "default_value", False))
    if sfi_defined_for is not None:
        sfi_elig = (
            np.asarray(
                simulation.calculate(
                    sfi_defined_for, period, map_to=sfi_var.entity.key
                ),
                dtype=float,
            )
            > 0
        )
        base_val = where(exp_sfi_cur | sfi_elig, base_val, sfi_default)

    if not in_linked_pair.any():
        return base_val

    exp_tui, val_tui = _explicit_bool_input(tax_unit, "tax_unit_itemizes", period)
    exp_sfi, val_sfi = _explicit_bool_input(tax_unit, "separate_filer_itemizes", period)
    if _is_tax_unit_itemizes_reformed(simulation, period):
        if _is_variable_abolished_or_disabled(simulation, period, "tax_unit_itemizes"):
            reformed_tui = np.zeros(tax_unit.count, dtype=bool)
        else:
            probe_name = _unique_ny_branch_name(simulation, "__fed_mfs_ref_probe")
            probe = None
            try:
                probe = get_override_branch(
                    simulation,
                    probe_name,
                    period,
                    {"separate_filer_itemizes": np.zeros(tax_unit.count, dtype=bool)},
                )
                probe._is_fed_hoh_probe = True
                reformed_tui = np.asarray(
                    probe.calculate("tax_unit_itemizes", period), dtype=bool
                )
            finally:
                release_ny_itemization_branch(simulation, probe_name, probe)
        final_tui = where(exp_tui, val_tui, reformed_tui)
    else:
        linked_choice = _linked_mfs_pair_itemizes(
            tax_unit, period, parameters, linked_heads
        )
        final_tui = where(exp_tui, val_tui, linked_choice)

    marital_unit = tax_unit.members.marital_unit
    head_item = linked_heads & tax_unit.project(final_tui | (exp_sfi & val_sfi))
    pair_item_head = marital_unit.any(head_item)
    linked_sfi = tax_unit.any(linked_heads & pair_item_head)
    if sfi_defined_for is not None:
        linked_sfi = where(exp_sfi_cur | sfi_elig, linked_sfi, sfi_default)
    return where(in_linked_pair, linked_sfi, base_val)


class separate_filer_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    definition_period = YEAR
    label = "Separate filer itemizes"
    documentation = (
        "Whether the taxpayer in this tax unit has a spouse who files "
        "separately and itemizes deductions (IRC section 63(c)(6)(A)). "
        "Kept as a structural input variable for export; linked separate "
        "and head-of-household spouse coordination is resolved dynamically "
        "at calculation time."
    )
    reference = "https://www.law.cornell.edu/uscode/text/26/63#c_6_A"
