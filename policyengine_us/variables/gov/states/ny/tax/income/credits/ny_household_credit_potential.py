from policyengine_core.periods import DAY, MONTH, YEAR, period as as_period
from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period


def _expand_annual_alias_years(raw_period):
    """Return annual ``Period``s that ``raw_period`` stores into in Core."""
    if isinstance(raw_period, (bool, np.bool_)):
        return []
    try:
        p_key = as_period(raw_period)
    except Exception:
        return []
    if p_key is None:
        return []
    if p_key.unit == YEAR and p_key.size == 1:
        if p_key.start.day != 1 or p_key.start.month != 1:
            return []
        return [p_key]
    if p_key.unit not in (DAY, MONTH) or p_key.size < 1 or p_key.start.day != 1:
        return []
    start = p_key.start
    end = start.offset(p_key.size, p_key.unit)
    is_date = p_key.unit == DAY and p_key.size == 1
    is_short_months = p_key.unit == MONTH and end < start.offset(1, YEAR)
    is_whole_years = end.day == 1 and end.month == start.month and end > start
    if is_date or is_short_months:
        return [start.period(YEAR)]
    if is_whole_years:
        years = []
        cur = start.period(YEAR)
        while cur.start < end:
            years.append(cur)
            cur = cur.offset(1)
        return years
    return []


def _period_targets_year(raw_period, target_period):
    """Return True if ``raw_period`` stores into ``target_period`` in Core."""
    if isinstance(raw_period, (bool, np.bool_)):
        return False
    try:
        p_key = as_period(raw_period)
    except Exception:
        return str(raw_period) == str(target_period)
    if p_key is None:
        return False
    if p_key == target_period:
        return True
    if target_period.unit != YEAR or target_period.size != 1:
        return False
    return target_period in _expand_annual_alias_years(p_key)


def _is_linked_marital_pair(person):
    """Return per-person mask for 2-person marital pairs that represent spouses.

    Explicitly declared ``marital_units`` represent spouses even when they live
    at separate addresses (N.Y. Tax Law §§ 615(b)(1), 606(b)(3)(C)). When a
    batch situation omits ``marital_units``, Core places every person into a
    single default marital unit, so require co-residence in that fallback case.
    """
    marital_unit = person.marital_unit
    two_person = marital_unit.nb_persons() == 2
    home = person.household.members_entity_id
    same_home = marital_unit.min(home) == marital_unit.max(home)
    simulation = person.simulation
    situation = getattr(simulation, "_ltss_builder_input", None)
    if not isinstance(situation, dict):
        situation = getattr(simulation, "situation_input", None)
    if isinstance(situation, dict):
        declared_mus = situation.get("marital_units")
        if not isinstance(declared_mus, dict) or not declared_mus:
            return two_person & same_home
        declared_ids = {str(k) for k in declared_mus}
        axes = situation.get("axes")
        if not axes:
            mu_ids = marital_unit.ids
            declared_mu_flag = np.asarray(
                [str(mid) in declared_ids for mid in mu_ids], dtype=bool
            )
            return two_person & (same_home | marital_unit.project(declared_mu_flag))
        # Axes replicate declared marital units by appending cell suffixes;
        # check whether each marital unit was declared (not an auto-singleton).
        return two_person
    return two_person


def _explicit_mask_from_situation(
    tax_unit, variable_name, target_period, situation, default_period
):
    axes = situation.get("axes")
    has_axes = bool(isinstance(axes, (list, tuple)) and axes)
    tax_units = situation.get("tax_units")
    if not isinstance(tax_units, dict) or not tax_units:
        if not has_axes:
            return None
        tax_units = {}

    explicit_by_id = {}
    base_mask = []
    any_var_entry = False
    flat_periods = situation.get("_flat_periods")
    if isinstance(flat_periods, dict) and variable_name in flat_periods:
        for raw_fp in flat_periods[variable_name]:
            if _period_targets_year(raw_fp, target_period):
                any_var_entry = True
                break
    for unit_id, unit_data in tax_units.items():
        supplied = False
        if isinstance(unit_data, dict) and variable_name in unit_data:
            raw = unit_data[variable_name]
            if isinstance(raw, dict):
                for raw_key, raw_val in raw.items():
                    if _period_targets_year(raw_key, target_period):
                        any_var_entry = True
                        if raw_val is not None:
                            supplied = True
                            break
            elif raw is not None:
                if default_period is None or _period_targets_year(
                    default_period, target_period
                ):
                    any_var_entry = True
                    supplied = True
        explicit_by_id[str(unit_id)] = supplied
        base_mask.append(supplied)

    n_cells = 1
    if has_axes:
        for group in axes:
            if not isinstance(group, (list, tuple)) or not group:
                continue
            first_cnt = group[0].get("count") if isinstance(group[0], dict) else None
            if (
                isinstance(first_cnt, (int, np.integer))
                and not isinstance(first_cnt, (bool, np.bool_))
                and int(first_cnt) >= 1
            ):
                n_cells *= int(first_cnt)

    n_pre_target = (
        tax_unit.count // n_cells
        if has_axes and tax_unit.count % n_cells == 0
        else tax_unit.count
    )
    if len(base_mask) < n_pre_target:
        base_mask.extend([False] * (n_pre_target - len(base_mask)))

    cur_base_ids = getattr(tax_unit.simulation, "_ny_base_tu_ids", None)
    if cur_base_ids is None:
        _p_sim = getattr(tax_unit.simulation, "parent", None)
        while _p_sim is not None and cur_base_ids is None:
            cur_base_ids = getattr(_p_sim, "_ny_base_tu_ids", None)
            _p_sim = getattr(_p_sim, "parent", None)

    if has_axes:
        sit_tu_ids = (
            [str(k) for k in tax_units.keys()] if isinstance(tax_units, dict) else []
        )
        raw_base_ids = situation.get("_base_tu_ids")
        build_base_ids = (
            [str(u) for u in raw_base_ids]
            if isinstance(raw_base_ids, (list, tuple)) and raw_base_ids
            else sit_tu_ids
        )
        for group in axes:
            if not isinstance(group, (list, tuple)) or not group:
                continue
            for axis in group:
                if isinstance(axis, dict) and axis.get("name") == variable_name:
                    ax_period = axis.get("period")
                    if ax_period is None:
                        ax_period = default_period
                    if ax_period is not None and not _period_targets_year(
                        ax_period, target_period
                    ):
                        continue
                    any_var_entry = True
                    idx = axis.get("index", 0)
                    if isinstance(idx, (int, np.integer)) and not isinstance(
                        idx, (bool, np.bool_)
                    ):
                        idx_int = int(idx)
                        if 0 <= idx_int < len(base_mask):
                            base_mask[idx_int] = True
                        if 0 <= idx_int < len(build_base_ids):
                            explicit_by_id[build_base_ids[idx_int]] = True
                        elif (
                            cur_base_ids is not None
                            and 0 <= idx_int < len(cur_base_ids)
                            and sit_tu_ids == cur_base_ids[: len(sit_tu_ids)]
                        ):
                            explicit_by_id[str(cur_base_ids[idx_int])] = True

    if not any_var_entry:
        return None
    n_base = len(base_mask)
    if not has_axes:
        tu_ids = getattr(tax_unit, "ids", None)
        if (
            cur_base_ids is not None
            and len(cur_base_ids) > 0
            and tax_unit.count % len(cur_base_ids) == 0
            and explicit_by_id
            and (
                tu_ids is None
                or len(cur_base_ids) != tax_unit.count
                or [str(uid) for uid in tu_ids] != cur_base_ids
            )
        ):
            n_cur_cells = tax_unit.count // len(cur_base_ids)
            aligned = np.asarray(
                [explicit_by_id.get(str(uid), False) for uid in cur_base_ids],
                dtype=bool,
            )
            return np.tile(aligned, n_cur_cells)
        if tu_ids is not None and len(tu_ids) == tax_unit.count:
            return np.asarray(
                [explicit_by_id.get(str(uid), False) for uid in tu_ids], dtype=bool
            )
        if n_base == tax_unit.count:
            return np.asarray(base_mask, dtype=bool)
        if n_base < tax_unit.count:
            padded = np.zeros(tax_unit.count, dtype=bool)
            padded[:n_base] = np.asarray(base_mask, dtype=bool)
            return padded
        return np.ones(tax_unit.count, dtype=bool)

    if tax_unit.count % n_cells == 0:
        n_pre = tax_unit.count // n_cells
        if cur_base_ids is not None and len(cur_base_ids) == n_pre and explicit_by_id:
            aligned = np.asarray(
                [explicit_by_id.get(str(uid), False) for uid in cur_base_ids],
                dtype=bool,
            )
            return np.tile(aligned, n_cells)
        if n_pre == n_base:
            return np.tile(np.asarray(base_mask, dtype=bool), n_cells)
        if n_base < n_pre:
            pre_mask = np.zeros(n_pre, dtype=bool)
            pre_mask[:n_base] = np.asarray(base_mask, dtype=bool)
            return np.tile(pre_mask, n_cells)
    return np.ones(tax_unit.count, dtype=bool)


def _tax_unit_explicit_input_mask(
    tax_unit, variable_name, period, *, storage_branch=None
):
    """Per-tax-unit mask of entries explicitly supplied for ``variable_name``."""
    from policyengine_core.holders.helpers import get_stored_input

    simulation = tax_unit.simulation
    target_period = as_period(period)
    holder = simulation.get_holder(variable_name)
    if storage_branch is not None:
        if (
            holder is None
            or get_stored_input(holder, target_period, storage_branch) is None
        ):
            return np.zeros(tax_unit.count, dtype=bool)
        active_branches = {storage_branch}
    else:
        if not has_input_for_period(simulation, variable_name, period):
            return np.zeros(tax_unit.count, dtype=bool)
        visible_order = (
            tuple(simulation._get_visible_branch_names())
            if hasattr(simulation, "_get_visible_branch_names")
            else (getattr(simulation, "branch_name", "default"),)
        )
        visible_branches = set(visible_order)
        eff_bn = None
        if holder is not None:
            for bn in visible_order:
                if get_stored_input(holder, target_period, bn) is not None:
                    eff_bn = bn
                    break
        active_branches = {eff_bn} if eff_bn is not None else visible_branches

    events = []
    live_sets = getattr(holder, "_ltss_set_inputs", None) or ()
    live_seqs = getattr(holder, "_ltss_set_input_seq", None) or {}
    for bn, p_set in live_sets:
        if bn in active_branches and p_set == target_period:
            seq = live_seqs.get((bn, p_set))
            events.append((seq if seq is not None else float("inf"), 1, "live", None))

    del_events = getattr(holder, "_ltss_del_events", None)
    if isinstance(del_events, dict):
        del_iter = (
            (bn_del, p_del, seq_del) for (bn_del, p_del), seq_del in del_events.items()
        )
    else:
        del_iter = del_events or ()
    for bn_del, p_del, seq_del in del_iter:
        if bn_del in active_branches and (
            p_del is None
            or p_del == target_period
            or (target_period.start >= p_del.start and target_period.stop <= p_del.stop)
        ):
            events.append((seq_del, 2, "del", None))

    history = getattr(simulation, "_ltss_builder_history", None)
    if isinstance(history, list) and history:
        for idx, entry in enumerate(history):
            if isinstance(entry, tuple) and len(entry) >= 5:
                sit, def_p, seq, b_bn, merged_periods = entry[:5]
                eff_build_bn = "default" if b_bn is None else b_bn
                if eff_build_bn not in active_branches:
                    continue
                events.append((seq, 0, "build", (sit, def_p, merged_periods)))
            elif isinstance(entry, tuple) and len(entry) == 2:
                if "default" not in active_branches:
                    continue
                sit, def_p = entry
                events.append((idx, 0, "build", (sit, def_p, {})))
    elif "default" in active_branches:
        situation = getattr(simulation, "_ltss_builder_input", None)
        if not isinstance(situation, dict):
            situation = getattr(simulation, "situation_input", None)
        if isinstance(situation, dict):
            events.append(
                (
                    0,
                    0,
                    "build",
                    (
                        situation,
                        getattr(simulation, "_ltss_builder_default_period", None),
                        {},
                    ),
                )
            )

    if not events:
        return np.ones(tax_unit.count, dtype=bool)

    events.sort(key=lambda item: (item[0], item[1]))
    mask = None
    for _seq, _kind_ord, kind, payload in events:
        if kind == "del":
            mask = None
            continue
        if kind == "live":
            mask = np.ones(tax_unit.count, dtype=bool)
            continue
        sit, def_p, merged_periods = payload
        if not isinstance(sit, dict):
            continue
        b_mask = _explicit_mask_from_situation(
            tax_unit, variable_name, target_period, sit, def_p
        )
        was_merged = target_period in (merged_periods or {}).get(variable_name, ())
        if b_mask is None:
            continue
        if was_merged and mask is not None:
            mask = mask | b_mask
        else:
            mask = b_mask
    if mask is not None:
        return mask
    return np.ones(tax_unit.count, dtype=bool)


def _is_variable_abolished_or_disabled(simulation, period, variable_name):
    var = simulation.tax_benefit_system.variables.get(variable_name)
    if (
        var is None
        or getattr(var, "is_neutralized", False)
        or getattr(var, "is_deleted", False)
    ):
        return True
    try:
        abol_node = simulation.tax_benefit_system.parameters(period).gov.abolitions
        if variable_name in abol_node and bool(abol_node[variable_name]):
            return True
    except Exception:
        pass
    return False


def linked_separate_spouse_household_inputs(
    tax_unit, period, separate, own_agi, own_exemptions
):
    """Resolve spouse AGI and exemptions for NY/NYC MFS household credits.

    When both married spouses are modeled in the same marital unit (either two
    SEPARATE returns or one SEPARATE return with a HEAD_OF_HOUSEHOLD spouse),
    use the linked spouse's actual NY recomputed federal AGI and exemptions for
    any SEPARATE return that did not explicitly supply an override, rather than
    duplicating the filer's own AGI or tax-unit size (N.Y. Tax Law sections
    606(b)(2)(B), 606(b)(3)(C), and 1310(d)(3)(C); IT-201 Tables 3 and 6).

    Under PolicyEngine's statute-first policy, both spouses' incomes use NY
    recomputed federal AGI per N.Y. Tax Law section 607(a) (which decoupled
    from the 2020 CARES Act above-the-line charitable deduction); 2020 IT-201
    instructions page 23 Note 4 instead direct using unadjusted federal AGI for
    a spouse not required to file a NY return, which callers can supply
    explicitly via ``spouse_separate_adjusted_gross_income``.
    """
    spouse_agi = tax_unit("spouse_separate_adjusted_gross_income", period)
    spouse_exemptions = tax_unit("spouse_separate_tax_unit_size", period)
    if not separate.any():
        return spouse_agi, spouse_exemptions

    person = tax_unit.members
    marital_unit = person.marital_unit
    filing_status = tax_unit("filing_status", period)
    hoh = filing_status == filing_status.possible_values.HEAD_OF_HOUSEHOLD
    head = person("is_tax_unit_head", period)
    sep_head = head & tax_unit.project(separate)
    hoh_head = head & tax_unit.project(hoh)
    pair_head = sep_head | hoh_head
    linked_pair_head = (
        pair_head
        & _is_linked_marital_pair(person)
        & (
            (marital_unit.sum(sep_head) == 2)
            | ((marital_unit.sum(sep_head) == 1) & (marital_unit.sum(hoh_head) == 1))
        )
    )
    linked_sep_head = sep_head & linked_pair_head
    if not linked_sep_head.any():
        return spouse_agi, spouse_exemptions

    simulation = tax_unit.simulation
    in_linked_pair = tax_unit.any(linked_sep_head)
    if not _is_variable_abolished_or_disabled(
        simulation, period, "spouse_separate_adjusted_gross_income"
    ):
        explicit_agi = _tax_unit_explicit_input_mask(
            tax_unit, "spouse_separate_adjusted_gross_income", period
        )
        if (in_linked_pair & ~explicit_agi).any():
            head_agi = where(linked_pair_head, tax_unit.project(own_agi), 0)
            linked_spouse_agi = tax_unit.sum(
                where(linked_sep_head, marital_unit.sum(head_agi) - head_agi, 0)
            )
            spouse_agi = where(
                in_linked_pair & ~explicit_agi, linked_spouse_agi, spouse_agi
            )

    if not _is_variable_abolished_or_disabled(
        simulation, period, "spouse_separate_tax_unit_size"
    ):
        explicit_size = _tax_unit_explicit_input_mask(
            tax_unit, "spouse_separate_tax_unit_size", period
        )
        if (in_linked_pair & ~explicit_size).any():
            head_exemptions = where(
                linked_pair_head, tax_unit.project(own_exemptions), 0
            )
            linked_spouse_exemptions = tax_unit.sum(
                where(
                    linked_sep_head,
                    marital_unit.sum(head_exemptions) - head_exemptions,
                    0,
                )
            )
            spouse_exemptions = where(
                in_linked_pair & ~explicit_size,
                linked_spouse_exemptions,
                spouse_exemptions,
            )

    return spouse_agi, spouse_exemptions


class ny_household_credit_potential(Variable):
    value_type = float
    entity = TaxUnit
    label = "NY household credit"
    unit = USD
    definition_period = YEAR
    reference = "https://www.nysenate.gov/legislation/laws/TAX/606"  # (b)
    defined_for = StateCode.NY

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.credits.household_credit
        filing_status = tax_unit("filing_status", period)
        filing_statuses = filing_status.possible_values
        # Include spouse's AGI and exemptions if filing separately
        # (Tax Law sections 606(b)(2)(B) and 606(b)(3)(C)).
        own_agi = tax_unit("ny_recomputed_federal_agi", period)
        own_exemptions = tax_unit("exemptions_count", period)
        separate = filing_status == filing_statuses.SEPARATE
        spouse_agi, spouse_exemptions = linked_separate_spouse_household_inputs(
            tax_unit, period, separate, own_agi, own_exemptions
        )
        agi = own_agi + spouse_agi
        # Single filers: based only on AGI.
        single = filing_status == filing_statuses.SINGLE
        # Use `right=True` to reflect "over...but not over".
        amount_if_single = p.single.calc(agi, right=True)
        single_amount = single * amount_if_single
        # All others are based on AGI and the number of exemptions. Tax Law
        # 606(b)(2)(B) and (3)(B) count "the number of exemptions for which
        # the taxpayer (or in the case of a husband and wife, taxpayers) is
        # entitled to a deduction" for federal purposes, which leaves out a
        # filer whom another taxpayer can claim (exemptions_count).
        size = own_exemptions + spouse_exemptions
        non_single_base = p.non_single.base.calc(agi, right=True)
        non_single_additional = p.non_single.additional.calc(agi, right=True)
        # The statute adds the additional amount for each exemption beyond one.
        # With no exemptions (both spouses of a refund-only joint return can
        # be claimed) that is one less than none, so the base is reduced;
        # the credit is not negative.
        total_amount_if_not_single = max_(
            non_single_base + non_single_additional * (size - 1), 0
        )
        # Tax Law 606(b)(3)(C) permits a husband or wife filing a separate
        # return "one-half the credit otherwise allowed his or her household".
        # The IT-201 instructions say under Table 3 that "The credit amounts
        # have been rounded", and the table rounds each half up to a whole
        # dollar; the model follows the statute.
        amount_if_not_single = total_amount_if_not_single / where(separate, 2, 1)
        non_single_amount = amount_if_not_single * ~single
        # Tax Law 606(b)(3)(B) defines a household as a husband and wife, a
        # head of household, a surviving spouse, or an unmarried individual
        # for whom a deduction under IRC 151(c) is not "allowable to another
        # taxpayer". Only a single filer is excluded for being claimable; the
        # other households count only the exemptions they are entitled to.
        # The IT-201 instructions say at line 40, "If you marked the Yes box at
        # item C ... you do not qualify for this credit", for every return; the
        # model follows the statute.
        dependent_filer = tax_unit("head_or_spouse_is_dependent_elsewhere", period)
        return where(dependent_filer & single, 0, single_amount + non_single_amount)
