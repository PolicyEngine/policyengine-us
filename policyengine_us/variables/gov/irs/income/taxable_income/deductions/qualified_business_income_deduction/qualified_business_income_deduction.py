from fractions import Fraction

from policyengine_core.periods import period as as_period
from policyengine_us.model_api import *
from policyengine_us.tools.qbi_overlap_inputs import (
    OVERLAP_EXPLICIT_MARKER,
    OVERLAP_VARIABLE,
    _target_annual_periods,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_earned_income_limit import (
    form_7206_line_7,
)


def _to_exact_fraction(value):
    val = float(value)
    if abs(val * 100.0 - round(val * 100.0)) < 1e-7:
        return Fraction(round(val * 100.0), 100)
    return Fraction(val)


def _period_targets_exact_year(raw_period, target_period):
    """Return True if ``raw_period`` actually writes into ``target_period`` in Core."""
    years = _target_annual_periods(raw_period)
    if years is not None:
        return target_period in years
    try:
        p_key = as_period(raw_period)
    except Exception:
        return str(raw_period) == str(target_period)
    return p_key == target_period


def _person_explicit_input_mask(person, variable_name, period):
    """Per-person boolean mask of entries explicitly supplied for ``variable_name``."""
    simulation = person.simulation
    if not has_input_for_period(simulation, variable_name, period):
        return np.zeros(person.count, dtype=bool)
    target_period = as_period(period)
    holder = simulation.get_holder(variable_name)
    live_sets = getattr(holder, "_ltss_set_inputs", None) or ()
    if live_sets:
        visible_branches = {getattr(simulation, "branch_name", "default")}
        cur = getattr(simulation, "parent_branch", None)
        seen = {id(simulation)}
        while cur is not None and id(cur) not in seen:
            seen.add(id(cur))
            visible_branches.add(getattr(cur, "branch_name", "default"))
            cur = getattr(cur, "parent_branch", None)
        if any(
            bn in visible_branches and _period_targets_exact_year(p_set, target_period)
            for bn, p_set in live_sets
        ):
            return np.ones(person.count, dtype=bool)
    situation = getattr(simulation, "_ltss_builder_input", None)
    if not isinstance(situation, dict):
        situation = getattr(simulation, "situation_input", None)
    if not isinstance(situation, dict):
        return np.ones(person.count, dtype=bool)
    people = situation.get("people")
    if not isinstance(people, dict) or not people:
        return np.ones(person.count, dtype=bool)

    default_period = getattr(simulation, "_ltss_builder_default_period", None)
    base_mask = []
    for person_data in people.values():
        supplied = False
        if isinstance(person_data, dict) and variable_name in person_data:
            raw = person_data[variable_name]
            if isinstance(raw, dict):
                for raw_key, raw_val in raw.items():
                    if raw_val is None:
                        continue
                    if _period_targets_exact_year(raw_key, target_period):
                        supplied = True
                        break
            elif raw is not None:
                supplied = (
                    True
                    if default_period is None
                    else _period_targets_exact_year(default_period, target_period)
                )
        base_mask.append(supplied)

    axes = situation.get("axes")
    if isinstance(axes, (list, tuple)):
        for group in axes:
            if not isinstance(group, (list, tuple)):
                continue
            for axis in group:
                if isinstance(axis, dict) and axis.get("name") == variable_name:
                    ax_period = axis.get("period")
                    if ax_period is None:
                        ax_period = default_period
                    if ax_period is not None and not _period_targets_exact_year(
                        ax_period, target_period
                    ):
                        continue
                    idx = axis.get("index", 0)
                    if isinstance(idx, (int, np.integer)) and not isinstance(
                        idx, (bool, np.bool_)
                    ):
                        idx_int = int(idx)
                        if 0 <= idx_int < len(base_mask):
                            base_mask[idx_int] = True

    n_base = len(base_mask)
    if n_base == person.count:
        return np.asarray(base_mask, dtype=bool)
    if person.count % n_base == 0:
        return np.tile(np.asarray(base_mask, dtype=bool), person.count // n_base)
    return np.ones(person.count, dtype=bool)


def _is_f32_cent(values):
    arr = np.asarray(values)
    if arr.dtype == np.float64:
        return _is_exact_cent_f64(arr)
    arr64 = arr.astype(np.float64)
    rounded = np.round(arr64, 2)
    return rounded.astype(np.float32) == arr.astype(np.float32)


def _is_exact_cent_f64(values):
    arr64 = np.asarray(values, dtype=np.float64)
    return np.abs(arr64 * 100.0 - np.round(arr64 * 100.0)) < 1e-7


def _normalize_f32_cents(values):
    """Recover exact cent values from float32 storage without altering sub-cent inputs."""
    arr = np.asarray(values)
    if arr.dtype == np.float64:
        return np.where(_is_exact_cent_f64(arr), np.round(arr, 2), arr)
    arr64 = arr.astype(np.float64)
    return np.where(_is_f32_cent(arr), np.round(arr64, 2), arr64)


def _exact_cent_linear(terms, count=None):
    """Evaluate a signed sum of arrays in exact integer cents when all terms are cent-exact."""
    if not terms:
        return np.zeros(0 if count is None else count, dtype=np.float64)
    all_cent = np.ones_like(np.asarray(terms[0][1], dtype=np.float64), dtype=bool)
    cents_total = np.zeros_like(
        np.asarray(terms[0][1], dtype=np.float64), dtype=np.float64
    )
    f64_total = np.zeros_like(cents_total, dtype=np.float64)
    for sign, arr in terms:
        norm = _normalize_f32_cents(arr)
        all_cent = all_cent & _is_f32_cent(arr)
        cents_total = cents_total + sign * np.round(norm * 100.0)
        f64_total = f64_total + sign * norm
    return np.where(all_cent, cents_total / 100.0, f64_total)


def _is_variable_abolished(simulation, variable_name, period):
    variable = simulation.tax_benefit_system.get_variable(variable_name)
    if variable is None or getattr(variable, "is_neutralized", False):
        return True
    try:
        return bool(
            simulation.tax_benefit_system.parameters(period).gov.abolitions[
                variable_name
            ]
        )
    except Exception:
        return False


def _has_reformed_formula(simulation, variable_name, period):
    """Return True when a reform replaced ``variable_name``'s baseline formula."""
    variable = simulation.tax_benefit_system.get_variable(variable_name)
    if variable is None:
        return True
    active = variable.get_formula(period)
    if active is None:
        return True
    from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.qualified_business_income import (
        qualified_business_income as _baseline_qbi,
    )
    from policyengine_us.variables.gov.irs.income.taxable_income.deductions.qualified_business_income_deduction.sstb_qualified_business_income import (
        sstb_qualified_business_income as _baseline_sstb_qbi,
    )

    baseline_cls = (
        _baseline_qbi
        if variable_name == "qualified_business_income"
        else _baseline_sstb_qbi
    )
    baseline_fn = getattr(baseline_cls, "formula", None)
    return active.__code__ != baseline_fn.__code__


def _has_reformed_pass_through_or_estate(simulation, variable_name, period):
    """Return True when a reform altered baseline pass-through or estate definition."""
    variable = simulation.tax_benefit_system.get_variable(variable_name)
    if variable is None:
        return True
    if variable.get_formula(period) is not None:
        return True
    if getattr(variable, "subtracts", None):
        return True
    adds = list(getattr(variable, "adds", None) or [])
    if variable_name == "partnership_s_corp_income":
        return sorted(adds) != ["partnership_income", "s_corp_income"]
    return bool(adds)


def _deduction_f64(person, variable_name, period):
    """Keep capped float32 deductions exact; cent-normalize explicit or uncapped pass-through inputs."""
    raw = person(variable_name, period)
    raw_f32 = np.asarray(raw, dtype=np.float32)
    raw_f64 = np.asarray(raw, dtype=np.float64)
    explicit = _person_explicit_input_mask(person, variable_name, period)
    res = (
        where(explicit, _normalize_f32_cents(raw), raw_f64)
        if explicit.any()
        else raw_f64
    )
    if variable_name == "self_employed_pension_contribution_ald_person":
        contrib = person("self_employed_pension_contributions", period)
        uncapped = (~explicit) & (raw_f32 == np.asarray(contrib, dtype=np.float32))
        if uncapped.any():
            res = where(uncapped, _normalize_f32_cents(contrib), res)
    elif variable_name == "self_employed_health_insurance_ald_person":
        prem = person("self_employed_health_insurance_premiums", period)
        ltc = person("self_employed_long_term_care_premiums", period)
        prem_sum_f32 = np.asarray(prem, dtype=np.float32) + np.asarray(
            ltc, dtype=np.float32
        )
        uncapped = (~explicit) & (raw_f32 == prem_sum_f32)
        if uncapped.any():
            res = where(
                uncapped,
                _exact_cent_linear([(1, prem), (1, ltc)], person.count),
                res,
            )
    return res


def _owners_draw_params(person, period, parameters):
    tbs = person.simulation.tax_benefit_system
    if "owners_draw_niit_exclusion" not in tbs.variables:
        return None
    try:
        draw = parameters(period).gov.contrib.ssa.owners_draw
        if draw.in_effect and period.start.year >= draw.start_year:
            return draw
    except Exception:
        pass
    return None


def _overlap_explicit_mask(person, period, overlap_values):
    simulation = person.simulation
    if _is_variable_abolished(simulation, OVERLAP_VARIABLE, period):
        return np.zeros(person.count, dtype=bool)
    if not _is_variable_abolished(simulation, OVERLAP_EXPLICIT_MARKER, period):
        marker = np.asarray(person(OVERLAP_EXPLICIT_MARKER, period), dtype=bool)
        return marker | (np.asarray(overlap_values) != 0)
    return np.asarray(overlap_values) != 0


class qualified_business_income_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Qualified business income deduction for tax unit"
    documentation = (
        "Qualified business income deduction under IRC section 199A, including "
        "the section 199A(i) active-business minimum deduction. Because the "
        "model does not track per-business material participation separately "
        "from passive-income inputs, omitted passive pass-through and passive "
        "estate income inputs default to zero (treating direct QBI without "
        "passive inputs as active), while rental_income and farm_rent_income "
        "are classified as passive."
    )
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/199A#a",
        "https://www.law.cornell.edu/uscode/text/26/199A#b_1",
        "https://www.irs.gov/pub/irs-prior/p535--2018.pdf",
        "https://www.irs.gov/pub/irs-prior/f8995--2025.pdf",
        "https://www.irs.gov/pub/irs-prior/i8995--2025.pdf#page=4",
        # PDF pages 91-92
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=91",
        "https://www.govinfo.gov/content/pkg/CFR-2025-title26-vol4/pdf/CFR-2025-title26-vol4-sec1-199A-3.pdf#page=3",
    )

    def formula(tax_unit, period, parameters):
        # compute sum of QBID amounts for the head and spouse following
        # logic in 2018 IRS Publication 535, Worksheet 12-A, line 16. The
        # deduction is the taxpayer's, from their own (and, on a joint
        # return, their spouse's) qualified business income; a tax unit
        # dependent with business income takes their deduction on their
        # own return.
        person = tax_unit.members
        filer = ~person("is_tax_unit_dependent", period)
        qbid_amt = person("qbid_amount", period)
        uncapped_qbid = tax_unit.sum(qbid_amt * filer)
        # apply taxinc cap at the TaxUnit level following 26 U.S.C.
        # 199A(a)(2): 20 percent of taxable income over net capital gain
        # (2025 Form 8995 lines 11-14, Form 8995-A lines 33-36)
        taxinc_less_qbid = tax_unit("taxable_income_less_qbid", period)
        netcg_qdiv = tax_unit("section_199a_net_capital_gain", period)
        p = parameters(period).gov.irs.deductions.qbi
        taxinc_cap = p.max.rate * max_(0, taxinc_less_qbid - netcg_qdiv)
        pre_floor_qbid = min_(uncapped_qbid, taxinc_cap)
        if p.deduction_floor.in_effect:
            # Section 199A(i) uses active QBI. Apply the section 199A(d)(3)
            # SSTB exclusion before netting signed active income.
            simulation = tax_unit.simulation
            filing_status = tax_unit("filing_status", period)
            start_64 = np.asarray(p.phase_out.start[filing_status], dtype=np.float64)
            length_64 = np.asarray(p.phase_out.length[filing_status], dtype=np.float64)
            taxinc_64 = np.asarray(taxinc_less_qbid, dtype=np.float64)
            excess_64 = max_(0.0, taxinc_64 - start_64)
            remaining_64 = where(length_64 > 0, max_(0.0, length_64 - excess_64), 0.0)
            business_is_qualified = person("business_is_qualified", period)
            pass_through_abolished = _is_variable_abolished(
                simulation, "partnership_s_corp_income", period
            )
            qualified_pass_through = (
                business_is_qualified
                & person("partnership_s_corp_income_would_be_qualified", period)
                & ("partnership_s_corp_income" in p.income_definition)
                & (not pass_through_abolished)
            )
            estate_abolished = _is_variable_abolished(
                simulation, "estate_income", period
            )
            qualified_estate = (
                business_is_qualified
                & person("estate_income_would_be_qualified", period)
                & ("estate_income" in p.income_definition)
                & (not estate_abolished)
            )
            passive_qbi = where(
                qualified_pass_through,
                person("passive_partnership_s_corp_income", period),
                0,
            )
            passive_estate_qbi = where(
                qualified_estate,
                person("passive_estate_income", period),
                0,
            )
            active_qbi, active_sstb_qbi, exact_parts = exclude_passive_qbi(
                person,
                period,
                parameters,
                p,
                business_is_qualified,
                qualified_pass_through,
                passive_qbi,
                passive_estate_qbi,
                person("qualified_business_income", period),
                person("sstb_qualified_business_income", period),
            )
            legacy_sstb = person("business_is_sstb", period)
            non_sstb = where(legacy_sstb, 0.0, active_qbi)
            sstb = active_sstb_qbi + where(legacy_sstb, active_qbi, 0.0)
            non_sstb_cent = tax_unit.all((~filer) | _is_exact_cent_f64(non_sstb))
            tu_non_sstb = where(
                non_sstb_cent,
                tax_unit.sum(np.round(non_sstb * 100.0) * filer) / 100.0,
                tax_unit.sum(non_sstb * filer),
            )
            sstb_cent = tax_unit.all((~filer) | _is_exact_cent_f64(sstb))
            tu_sstb = where(
                sstb_cent,
                tax_unit.sum(np.round(sstb * 100.0) * filer) / 100.0,
                tax_unit.sum(sstb * filer),
            )
            # Apply the section 199A(d)(3) phaseout ratio after summing across
            # filers in the tax unit using (tu_sstb * remaining) / length so
            # exact rational fractions (e.g. 10%) do not lose 1 ULP on $1,000.
            scaled_sstb = where(
                length_64 <= 0,
                0.0,
                where(
                    remaining_64 >= length_64,
                    tu_sstb,
                    where(
                        remaining_64 <= 0,
                        0.0,
                        np.divide(
                            tu_sstb * remaining_64,
                            length_64,
                            out=np.zeros_like(tu_sstb, dtype=np.float64),
                            where=length_64 > 0,
                        ),
                    ),
                ),
            )
            both_cent = _is_exact_cent_f64(tu_non_sstb) & _is_exact_cent_f64(
                scaled_sstb
            )
            total_active_qbi = where(
                both_cent,
                (np.round(tu_non_sstb * 100.0) + np.round(scaled_sstb * 100.0)) / 100.0,
                tu_non_sstb + scaled_sstb,
            )
            # Resolve floating-point rounding right at floor bracket boundaries
            # using exact rational arithmetic over cent-normalized components.
            floor_thresholds = [
                float(t)
                for t in getattr(p.deduction_floor.amount, "thresholds", ())
                if float(t) > 0
            ]
            if floor_thresholds:
                near_boundary = np.zeros(tax_unit.count, dtype=bool)
                for thresh in floor_thresholds:
                    near_boundary |= np.abs(total_active_qbi - thresh) < 1e-4
                if near_boundary.any():
                    total_active_qbi = np.array(
                        total_active_qbi, dtype=np.float64, copy=True
                    )
                    tu_ids = np.asarray(person.tax_unit.members_entity_id)
                    filer_arr = np.asarray(filer, dtype=bool)
                    legacy_arr = np.asarray(legacy_sstb, dtype=bool)
                    for u in np.flatnonzero(near_boundary):
                        members_u = np.flatnonzero((tu_ids == u) & filer_arr)
                        exact_non = Fraction(0)
                        exact_sstb = Fraction(0)
                        for j in members_u:
                            non_j = _exact_person_active_qbi(
                                active_qbi[j], exact_parts, j, is_sstb=False
                            )
                            sstb_j = _exact_person_active_qbi(
                                active_sstb_qbi[j], exact_parts, j, is_sstb=True
                            )
                            if legacy_arr[j]:
                                exact_sstb += non_j + sstb_j
                            else:
                                exact_non += non_j
                                exact_sstb += sstb_j
                        rem_u = float(remaining_64[u])
                        len_u = float(length_64[u])
                        if len_u <= 0 or rem_u <= 0:
                            exact_scaled_sstb = Fraction(0)
                        elif rem_u >= len_u:
                            exact_scaled_sstb = exact_sstb
                        else:
                            exact_scaled_sstb = (
                                exact_sstb * Fraction(rem_u) / Fraction(len_u)
                            )
                        exact_total = exact_non + exact_scaled_sstb
                        for thresh in floor_thresholds:
                            if abs(total_active_qbi[u] - thresh) < 1e-4:
                                exact_thresh = _to_exact_fraction(thresh)
                                if exact_total >= exact_thresh:
                                    if total_active_qbi[u] < thresh:
                                        total_active_qbi[u] = thresh
                                elif total_active_qbi[u] >= thresh:
                                    total_active_qbi[u] = np.nextafter(thresh, -np.inf)
            floor = p.deduction_floor.amount.calc(total_active_qbi)
            return max_(pre_floor_qbid, floor)
        return pre_floor_qbid


def _exact_person_active_qbi(val_f64, exact_parts, idx, *, is_sstb):
    """Re-evaluate one person's active QBI in exact Fraction over cent-exact inputs."""
    key = "sstb" if is_sstb else "non_sstb"
    if not exact_parts[f"use_exact_{key}"][idx]:
        return _to_exact_fraction(val_f64)
    se_tax_approx = exact_parts[f"se_tax_{key}"][idx]
    pension_approx = exact_parts[f"pension_{key}"][idx]
    sehi_approx = exact_parts[f"sehi_{key}"][idx]
    base = _to_exact_fraction(val_f64 + se_tax_approx + pension_approx + sehi_approx)
    pos_num = exact_parts[f"positive_active_{key}"][idx]
    pos_tot = exact_parts["positive_active_total"][idx]
    fallback_share = (
        _to_exact_fraction(pos_num) / _to_exact_fraction(pos_tot)
        if pos_tot > 0
        else Fraction(0)
    )
    se_ald = exact_parts["se_tax_ald"][idx]
    se_exact = Fraction(0)
    l5 = exact_parts["line_5"][idx]
    if se_ald != 0:
        if l5 > 0:
            se_num = exact_parts[f"active_{key}_se_profit"][idx]
            se_exact = (
                _to_exact_fraction(se_ald)
                * _to_exact_fraction(se_num)
                / _to_exact_fraction(l5)
            )
        else:
            se_exact = _to_exact_fraction(se_ald) * fallback_share
    tot_se = exact_parts["total_se_profit"][idx]
    sc_se_exact = (
        _to_exact_fraction(se_ald) * _to_exact_fraction(tot_se) / _to_exact_fraction(l5)
        if se_ald != 0 and l5 > 0 and tot_se > 0
        else Fraction(0)
    )
    pension_ald = exact_parts["pension_ald"][idx]
    pension_ald_exact = (
        max(Fraction(0), _to_exact_fraction(tot_se) - sc_se_exact)
        if exact_parts["pension_capped_sc"][idx]
        else _to_exact_fraction(pension_ald)
    )
    pension_exact = Fraction(0)
    if pension_ald_exact != 0:
        pos_sum = exact_parts["pos_se_sum"][idx]
        if tot_se > 0 and pos_sum > 0:
            p_num = exact_parts[f"pos_se_{key}"][idx]
            pension_exact = (
                pension_ald_exact
                * _to_exact_fraction(p_num)
                / _to_exact_fraction(pos_sum)
            )
        else:
            pension_exact = pension_ald_exact * fallback_share
    sehi_ald = exact_parts["sehi_ald"][idx]
    sehi_ald_exact = (
        max(Fraction(0), _to_exact_fraction(tot_se) - sc_se_exact - pension_ald_exact)
        if exact_parts["sehi_capped_sc"][idx]
        else _to_exact_fraction(sehi_ald)
    )
    sehi_exact = Fraction(0)
    if sehi_ald_exact != 0:
        if exact_parts["sehi_is_sc"][idx]:
            pos_sum = exact_parts["pos_se_sum"][idx]
            if tot_se > 0 and pos_sum > 0:
                p_num = exact_parts[f"pos_se_{key}"][idx]
                sehi_exact = (
                    sehi_ald_exact
                    * _to_exact_fraction(p_num)
                    / _to_exact_fraction(pos_sum)
                )
            else:
                sehi_exact = sehi_ald_exact * fallback_share
        elif not is_sstb and exact_parts["sehi_active_den"][idx] > 0:
            sehi_exact = (
                sehi_ald_exact
                * _to_exact_fraction(exact_parts["sehi_active_num"][idx])
                / _to_exact_fraction(exact_parts["sehi_active_den"][idx])
            )
        else:
            sehi_exact = _to_exact_fraction(sehi_approx)
    return base - se_exact - pension_exact - sehi_exact


def exclude_passive_qbi(
    person,
    period,
    parameters,
    p,
    business_is_qualified,
    qualified_pass_through,
    passive_qbi,
    passive_estate_qbi,
    non_sstb_qbi_raw,
    sstb_qbi_raw,
):
    simulation = person.simulation
    qbi_abolished = _is_variable_abolished(
        simulation, "qualified_business_income", period
    )
    sstb_abolished = _is_variable_abolished(
        simulation, "sstb_qualified_business_income", period
    )

    # Remove passive dollars before the pass-through components are summed
    # in float32. Normalize float32 cent representations before subtracting,
    # and honor a separately supplied combined amount as well.
    partnership = person("partnership_income", period)
    s_corp = person("s_corp_income", period)
    combined = person("partnership_s_corp_income", period)
    combined_supplied = _person_explicit_input_mask(
        person, "partnership_s_corp_income", period
    )
    components_supplied = _person_explicit_input_mask(
        person, "partnership_income", period
    ) | _person_explicit_input_mask(person, "s_corp_income", period)
    pt_reformed = (~combined_supplied) & _has_reformed_pass_through_or_estate(
        simulation, "partnership_s_corp_income", period
    )
    comp_sum_64 = _exact_cent_linear([(1, partnership), (1, s_corp)], person.count)
    combined_f32 = np.asarray(combined, dtype=np.float32)
    combined_matches_comp = (
        combined_f32
        == np.asarray(partnership, dtype=np.float32)
        + np.asarray(s_corp, dtype=np.float32)
    ) | (combined_f32 == np.asarray(comp_sum_64, dtype=np.float32))
    uses_components = (~pt_reformed) & (
        (~combined_supplied)
        | (
            combined_matches_comp
            & (
                components_supplied
                | (np.asarray(partnership) != 0)
                | (np.asarray(s_corp) != 0)
            )
        )
    )
    passive_qbi_64 = _normalize_f32_cents(passive_qbi)
    partnership_64 = _normalize_f32_cents(partnership)
    s_corp_64 = _normalize_f32_cents(s_corp)

    draw = _owners_draw_params(person, period, parameters)
    partnership_se_signed = _normalize_f32_cents(
        person("partnership_self_employment_net_earnings", period)
    )
    partnership_se = max_(0.0, partnership_se_signed)
    overlap_values = person(OVERLAP_VARIABLE, period)
    overlap_supplied = _overlap_explicit_mask(person, period, overlap_values)
    inferred_overlap_signed = where(
        partnership_se_signed < 0,
        max_(partnership_se_signed, min_(0.0, passive_qbi_64)),
        min_(partnership_se, max_(0.0, passive_qbi_64)),
    )
    if draw is not None:
        od_disjoint = np.asarray(
            person("owners_draw_subsets_are_disjoint", period), dtype=bool
        )
        od_overlap_raw = np.asarray(
            person("owners_draw_passive_se_overlap", period), dtype=np.float64
        )
        od_has_overlap = np.isfinite(od_overlap_raw)
        od_overlap = where(
            od_has_overlap,
            _normalize_f32_cents(where(od_has_overlap, od_overlap_raw, 0.0)),
            0.0,
        )
        inferred_overlap_signed = where(
            od_disjoint,
            0.0,
            where(od_has_overlap, od_overlap, inferred_overlap_signed),
        )
    passive_se_signed = where(
        overlap_supplied,
        _normalize_f32_cents(overlap_values),
        inferred_overlap_signed,
    )
    passive_se_signed = where(qualified_pass_through, passive_se_signed, 0.0)
    passive_se_income = max_(0.0, min_(partnership_se, passive_se_signed))
    active_partnership_se = max_(0.0, partnership_se - passive_se_income)
    active_partnership_se_signed = partnership_se_signed - passive_se_signed

    # Split passive_qbi across partnership_income and s_corp_income respecting
    # explicit passive SE attribution (so non-SE S-corp passive income never
    # reduces an active SE partnership under component-selective reforms).
    rem_passive_pt = passive_qbi_64 - passive_se_signed
    non_se_part_pt = partnership_64 - partnership_se_signed
    same_sign_part = ((rem_passive_pt > 0) & (non_se_part_pt > 0)) | (
        (rem_passive_pt < 0) & (non_se_part_pt < 0)
    )
    same_sign_scorp = ((rem_passive_pt > 0) & (s_corp_64 > 0)) | (
        (rem_passive_pt < 0) & (s_corp_64 < 0)
    )
    part_non_se_abs = where(same_sign_part, np.abs(non_se_part_pt), 0.0)
    scorp_same_abs = where(same_sign_scorp, np.abs(s_corp_64), 0.0)
    rem_denom_abs = part_non_se_abs + scorp_same_abs
    rem_part_share = where(
        rem_denom_abs > 0,
        np.divide(
            part_non_se_abs,
            rem_denom_abs,
            out=np.zeros_like(rem_denom_abs, dtype=np.float64),
            where=rem_denom_abs > 0,
        ),
        where(np.asarray(partnership) != 0, 1.0, 0.0),
    )
    passive_part_split = passive_se_signed + rem_passive_pt * rem_part_share
    passive_scorp_split = passive_qbi_64 - passive_part_split
    active_part_split = partnership_64 - passive_part_split
    active_scorp_split = s_corp_64 - passive_scorp_split

    baseline_pass_through_active = where(
        qualified_pass_through,
        where(
            uses_components,
            _exact_cent_linear([(1, partnership), (1, s_corp), (-1, passive_qbi)]),
            _exact_cent_linear([(1, combined), (-1, passive_qbi)]),
        ),
        0.0,
    )
    pt_includes_part = np.ones(person.count, dtype=bool)
    if pt_reformed.any():
        from policyengine_us.tools.period_branch import get_override_branch

        pt_ov_part = active_part_split
        pt_ov_scorp = active_scorp_split
        pt_reserved = set(simulation._get_visible_branch_names()) | set(
            simulation.branches
        )
        pt_bname = "__qbi_pt_active_eval"
        pt_suffix = 0
        while pt_bname in pt_reserved:
            pt_suffix += 1
            pt_bname = f"__qbi_pt_active_eval_{pt_suffix}"
        pt_branch = get_override_branch(
            simulation,
            pt_bname,
            period,
            {
                "passive_partnership_s_corp_income": np.zeros(
                    person.count, dtype=np.float32
                ),
                "eitc_passive_income_also_in_earned_income": np.zeros(
                    person.count, dtype=np.float32
                ),
                "partnership_income": np.asarray(pt_ov_part, dtype=np.float32),
                "partnership_self_employment_net_earnings": np.asarray(
                    active_partnership_se_signed, dtype=np.float32
                ),
                "s_corp_income": np.asarray(pt_ov_scorp, dtype=np.float32),
            },
            inherit_calculated=False,
        )
        try:
            reformed_pt_active = _normalize_f32_cents(
                pt_branch.calculate("partnership_s_corp_income", period)
            )
        finally:
            simulation.branches.pop(pt_bname, None)
        if (partnership_se > 0).any():
            pp_reserved = set(simulation._get_visible_branch_names()) | set(
                simulation.branches
            )
            pp_bname = "__qbi_pt_part_probe"
            pp_suffix = 0
            while pp_bname in pp_reserved:
                pp_suffix += 1
                pp_bname = f"__qbi_pt_part_probe_{pp_suffix}"
            pp_branch = get_override_branch(
                simulation,
                pp_bname,
                period,
                {
                    "passive_partnership_s_corp_income": np.zeros(
                        person.count, dtype=np.float32
                    ),
                    "eitc_passive_income_also_in_earned_income": np.zeros(
                        person.count, dtype=np.float32
                    ),
                    "partnership_income": np.full(
                        person.count, 1_000.0, dtype=np.float32
                    ),
                    "partnership_self_employment_net_earnings": np.full(
                        person.count, 1_000.0, dtype=np.float32
                    ),
                    "s_corp_income": np.zeros(person.count, dtype=np.float32),
                },
                inherit_calculated=False,
            )
            try:
                pp_val = np.asarray(
                    pp_branch.calculate("partnership_s_corp_income", period),
                    dtype=np.float64,
                )
            finally:
                simulation.branches.pop(pp_bname, None)
            pt_includes_part = np.abs(pp_val) > 1e-4
        pass_through_active = where(
            qualified_pass_through,
            where(pt_reformed, reformed_pt_active, baseline_pass_through_active),
            0.0,
        )
    else:
        pass_through_active = baseline_pass_through_active
    part_in_qbi = qualified_pass_through & ((~pt_reformed) | pt_includes_part)
    estate_supplied = _person_explicit_input_mask(person, "estate_income", period)
    estate_raw = person("estate_income", period)
    estate_reformed = (~estate_supplied) & _has_reformed_pass_through_or_estate(
        simulation, "estate_income", period
    )
    reformed_estate_active = None
    if estate_reformed.any():
        from policyengine_us.tools.period_branch import get_override_branch

        est_reserved = set(simulation._get_visible_branch_names()) | set(
            simulation.branches
        )
        est_bname = "__qbi_est_active_eval"
        est_suffix = 0
        while est_bname in est_reserved:
            est_suffix += 1
            est_bname = f"__qbi_est_active_eval_{est_suffix}"
        est_branch = get_override_branch(
            simulation,
            est_bname,
            period,
            {"passive_estate_income": np.zeros(person.count, dtype=np.float32)},
            inherit_calculated=False,
        )
        try:
            reformed_estate_active = _normalize_f32_cents(
                est_branch.calculate("estate_income", period)
            )
        finally:
            simulation.branches.pop(est_bname, None)
    eff_passive_estate_qbi = where(estate_reformed, 0.0, passive_estate_qbi)

    # Under IRC section 199A(i), only businesses with material participation
    # count toward active QBI. Form 4835 farm_rent_income is by definition
    # without material participation, and rental_income is classified passive.
    passive_only_sources = {"farm_rent_income", "rental_income"}
    other_terms = []
    orig_non_sstb_terms = []
    orig_non_sstb_gross_f32 = np.zeros(person.count, dtype=np.float32)
    orig_non_sstb_abs = np.zeros(person.count, dtype=np.float64)
    passive_only_abs = np.zeros(person.count, dtype=np.float64)
    for var in p.income_definition:
        var_val = person(var, period)
        var_qual = person(var + "_would_be_qualified", period)
        if var == "partnership_s_corp_income":
            eff_pt_f32 = where(
                uses_components,
                np.asarray(partnership, dtype=np.float32)
                + np.asarray(s_corp, dtype=np.float32),
                var_val,
            )
            orig_non_sstb_gross_f32 = orig_non_sstb_gross_f32 + eff_pt_f32 * var_qual
        else:
            orig_non_sstb_gross_f32 = orig_non_sstb_gross_f32 + var_val * var_qual
        qual_val = where(business_is_qualified & var_qual, var_val, 0.0)
        if var == "partnership_s_corp_income":
            orig_pt_term = where(
                qualified_pass_through,
                where(
                    uses_components,
                    _exact_cent_linear([(1, partnership), (1, s_corp)], person.count),
                    _normalize_f32_cents(combined),
                ),
                0.0,
            )
            orig_non_sstb_terms.append((1, orig_pt_term))
            orig_non_sstb_abs = orig_non_sstb_abs + where(
                qualified_pass_through,
                where(
                    uses_components,
                    np.abs(_normalize_f32_cents(partnership))
                    + np.abs(_normalize_f32_cents(s_corp)),
                    np.abs(_normalize_f32_cents(combined)),
                ),
                0.0,
            )
        else:
            if var == "estate_income" and reformed_estate_active is not None:
                active_est_val = where(
                    business_is_qualified & var_qual,
                    where(estate_reformed, reformed_estate_active, var_val),
                    0.0,
                )
                other_terms.append((1, active_est_val))
            elif var not in passive_only_sources:
                other_terms.append((1, qual_val))
            else:
                passive_only_abs = passive_only_abs + np.abs(
                    _normalize_f32_cents(qual_val)
                )
            orig_non_sstb_terms.append((1, qual_val))
            orig_non_sstb_abs = orig_non_sstb_abs + np.abs(
                _normalize_f32_cents(qual_val)
            )
    other_terms.append((-1, eff_passive_estate_qbi))
    orig_non_sstb_gross_64 = _exact_cent_linear(orig_non_sstb_terms, person.count)

    active_gross = _exact_cent_linear([(1, pass_through_active)] + other_terms)
    sstb_se_raw = person("sstb_self_employment_income", period)
    sstb_se_qual = person("sstb_self_employment_income_would_be_qualified", period)
    sstb_gross = _normalize_f32_cents(sstb_se_raw) * sstb_se_qual
    positive_sstb = max_(0.0, sstb_gross)

    # Fallback shares across positive active non-SSTB and SSTB income for
    # deductions without a specific business source (e.g. direct overrides).
    positive_active_non_sstb = max_(0.0, active_gross)
    positive_active_total = positive_active_non_sstb + positive_sstb
    active_non_sstb_share = np.divide(
        positive_active_non_sstb,
        positive_active_total,
        out=np.zeros_like(positive_active_total),
        where=positive_active_total > 0,
    )
    active_sstb_share = np.divide(
        positive_sstb,
        positive_active_total,
        out=np.zeros_like(positive_active_total),
        where=positive_active_total > 0,
    )

    def supplied(var):
        return has_input_for_period(simulation, var, period)

    # Split owners' draw profits subject to SECA between active and passive
    # pass-through income when material_participation_only is disabled.
    other_line_5_profits = np.zeros(person.count, dtype=np.float64)
    active_draw_se = np.zeros(person.count, dtype=np.float64)
    passive_draw_se = np.zeros(person.count, dtype=np.float64)
    if draw is not None and draw.half_seca_deduction:
        draw_profits = _normalize_f32_cents(
            person("owners_draw_niit_exclusion", period)
        )
        other_line_5_profits = draw_profits
        if draw.material_participation_only:
            active_draw_se = draw_profits
        else:
            raw_passive = _normalize_f32_cents(
                person("passive_partnership_s_corp_income", period)
            )
            raw_pass_through_active = where(
                uses_components,
                _exact_cent_linear(
                    [(1, partnership), (1, s_corp), (-1, raw_passive)], person.count
                ),
                _exact_cent_linear([(1, combined), (-1, raw_passive)], person.count),
            )
            passive_non_se = max_(0.0, raw_passive - passive_se_signed)
            active_non_se = max_(
                0.0, raw_pass_through_active - active_partnership_se_signed
            )
            draw_denom = passive_non_se + active_non_se
            passive_draw_share = np.divide(
                passive_non_se,
                draw_denom,
                out=np.zeros_like(draw_denom),
                where=draw_denom > 0,
            )
            passive_draw_se = draw_profits * passive_draw_share
            active_draw_se = draw_profits * (1.0 - passive_draw_share)

    # Split Schedule C profit between non-SSTB and SSTB for SE-tax, pension,
    # and Schedule C health insurance attribution (cent-normalized in float64).
    se_non_sstb_raw = person("self_employment_income", period)
    total_se_raw = person("total_self_employment_income", period)
    se_uses_components = np.asarray(total_se_raw, dtype=np.float32) == (
        np.asarray(se_non_sstb_raw, dtype=np.float32)
        + np.asarray(sstb_se_raw, dtype=np.float32)
    )
    total_se_exact = where(
        se_uses_components,
        _exact_cent_linear([(1, se_non_sstb_raw), (1, sstb_se_raw)], person.count),
        _normalize_f32_cents(total_se_raw),
    )
    total_se_profit = max_(0.0, total_se_exact)
    pos_se_non_sstb = max_(0.0, _normalize_f32_cents(se_non_sstb_raw))
    pos_se_sstb = max_(0.0, _normalize_f32_cents(sstb_se_raw))
    pos_se_sum = pos_se_non_sstb + pos_se_sstb
    sched_c_non_sstb_share = np.divide(
        pos_se_non_sstb,
        pos_se_sum,
        out=np.zeros_like(pos_se_sum),
        where=pos_se_sum > 0,
    )
    sched_c_sstb_share = np.divide(
        pos_se_sstb,
        pos_se_sum,
        out=np.zeros_like(pos_se_sum),
        where=pos_se_sum > 0,
    )
    exact_split = np.abs(total_se_profit - pos_se_sum) <= 1e-12
    sched_c_non_sstb = where(
        exact_split, pos_se_non_sstb, total_se_profit * sched_c_non_sstb_share
    )
    sched_c_sstb = where(exact_split, pos_se_sstb, total_se_profit * sched_c_sstb_share)
    farm_se = max_(0.0, _normalize_f32_cents(person("farm_operations_income", period)))

    # Attribute each QBI deduction directly in float64 to the business(es) that
    # generated it (Treas. Reg. §1.199A-3(b)(1)(vi)), preventing active losses
    # from erasing SE deductions and preventing SSTB or passive deductions from
    # reducing active non-SSTB QBI.
    active_ded_non_sstb = np.zeros(person.count, dtype=np.float64)
    active_ded_sstb = np.zeros(person.count, dtype=np.float64)
    passive_deductions = np.zeros(person.count, dtype=np.float64)

    income_def_set = set(p.income_definition)
    se_non_sstb_qual = (
        ("self_employment_income" in income_def_set)
        & business_is_qualified
        & person("self_employment_income_would_be_qualified", period)
    )
    farm_qual = (
        ("farm_operations_income" in income_def_set)
        & business_is_qualified
        & person("farm_operations_income_would_be_qualified", period)
    )
    sched_c_non_sstb_qual = where(se_non_sstb_qual, sched_c_non_sstb, 0.0)
    sched_c_sstb_qual = where(sstb_se_qual, sched_c_sstb, 0.0)
    farm_se_qual = where(farm_qual, farm_se, 0.0)

    se_tax_ald = np.zeros(person.count, dtype=np.float64)
    line_5 = np.zeros(person.count, dtype=np.float64)
    active_non_sstb_se_profit = np.zeros(person.count, dtype=np.float64)
    active_sstb_se_profit = np.zeros(person.count, dtype=np.float64)
    se_tax_non_sstb = np.zeros(person.count, dtype=np.float64)
    se_tax_sstb = np.zeros(person.count, dtype=np.float64)
    passive_se_tax = np.zeros(person.count, dtype=np.float64)

    if "self_employment_tax_ald_person" in p.deduction_definition:
        se_tax_ald = _deduction_f64(person, "self_employment_tax_ald_person", period)
        line_5 = total_se_profit + farm_se + partnership_se + other_line_5_profits
        active_non_sstb_se_profit = (
            sched_c_non_sstb_qual
            + farm_se_qual
            + where(part_in_qbi, active_partnership_se, 0.0)
            + where(qualified_pass_through, active_draw_se, 0.0)
        )
        active_sstb_se_profit = sched_c_sstb_qual
        passive_se_profit = where(part_in_qbi, passive_se_income, 0.0) + where(
            qualified_pass_through, passive_draw_se, 0.0
        )
        se_tax_non_sstb = where(
            line_5 > 0,
            se_tax_ald
            * np.divide(
                active_non_sstb_se_profit,
                line_5,
                out=np.zeros_like(line_5),
                where=line_5 > 0,
            ),
            se_tax_ald * active_non_sstb_share,
        )
        se_tax_sstb = where(
            line_5 > 0,
            se_tax_ald
            * np.divide(
                active_sstb_se_profit,
                line_5,
                out=np.zeros_like(line_5),
                where=line_5 > 0,
            ),
            se_tax_ald * active_sstb_share,
        )
        passive_se_tax = where(
            line_5 > 0,
            se_tax_ald
            * np.divide(
                passive_se_profit,
                line_5,
                out=np.zeros_like(line_5),
                where=line_5 > 0,
            ),
            0.0,
        )
        active_ded_non_sstb = active_ded_non_sstb + se_tax_non_sstb
        active_ded_sstb = active_ded_sstb + se_tax_sstb
        passive_deductions = passive_deductions + passive_se_tax

    sc_se_tax_f64 = np.where(
        line_5 > 0,
        se_tax_ald
        * np.divide(
            total_se_profit,
            line_5,
            out=np.zeros_like(line_5),
            where=line_5 > 0,
        ),
        0.0,
    )
    pension_ald = np.zeros(person.count, dtype=np.float64)
    pension_non_sstb = np.zeros(person.count, dtype=np.float64)
    pension_sstb = np.zeros(person.count, dtype=np.float64)
    pension_capped_sc = np.zeros(person.count, dtype=bool)
    if "self_employed_pension_contribution_ald_person" in p.deduction_definition:
        pension_ald = _deduction_f64(
            person, "self_employed_pension_contribution_ald_person", period
        )
        pension_explicit = _person_explicit_input_mask(
            person, "self_employed_pension_contribution_ald_person", period
        )
        sc_pension_cap = max_(0.0, total_se_profit - sc_se_tax_f64)
        pension_capped_sc = (
            (~pension_explicit)
            & (total_se_profit > 0)
            & (pension_ald > 0)
            & (
                np.abs(pension_ald - sc_pension_cap)
                <= 1e-3 * np.maximum(1.0, total_se_profit)
            )
        )
        if pension_capped_sc.any():
            pension_ald = where(pension_capped_sc, sc_pension_cap, pension_ald)
        pension_non_sstb = where(
            total_se_profit > 0,
            where(se_non_sstb_qual, pension_ald * sched_c_non_sstb_share, 0.0),
            pension_ald * active_non_sstb_share,
        )
        pension_sstb = where(
            total_se_profit > 0,
            where(sstb_se_qual, pension_ald * sched_c_sstb_share, 0.0),
            pension_ald * active_sstb_share,
        )
        active_ded_non_sstb = active_ded_non_sstb + pension_non_sstb
        active_ded_sstb = active_ded_sstb + pension_sstb

    sehi_ald = np.zeros(person.count, dtype=np.float64)
    sehi_non_sstb = np.zeros(person.count, dtype=np.float64)
    sehi_sstb = np.zeros(person.count, dtype=np.float64)
    passive_sehi = np.zeros(person.count, dtype=np.float64)
    sehi_is_sc = np.zeros(person.count, dtype=bool)
    sehi_capped_sc = np.zeros(person.count, dtype=bool)
    sehi_active_num = np.zeros(person.count, dtype=np.float64)
    sehi_active_den = np.zeros(person.count, dtype=np.float64)
    if "self_employed_health_insurance_ald_person" in p.deduction_definition:
        sehi_ald = _deduction_f64(
            person, "self_employed_health_insurance_ald_person", period
        )
        if (sehi_ald > 0).any():
            sehi_explicit = _person_explicit_input_mask(
                person, "self_employed_health_insurance_ald_person", period
            )
            plan_business = person(
                "self_employed_health_insurance_plan_business", period
            )
            businesses = plan_business.possible_values
            unspecified = plan_business == businesses.UNSPECIFIED
            is_sc = plan_business == businesses.SCHEDULE_C
            is_sf = plan_business == businesses.SCHEDULE_F
            is_part = plan_business == businesses.PARTNERSHIP
            is_scorp = plan_business == businesses.S_CORPORATION
            if unspecified.any():
                retirement_plan_deduction = person(
                    "self_employed_pension_contribution_ald_person", period
                )
                schedule_c_earned = max_(
                    0.0,
                    total_se_profit
                    - form_7206_line_7(
                        person,
                        period,
                        total_se_profit,
                        other_line_5_profits=other_line_5_profits,
                    )
                    - retirement_plan_deduction,
                )
                farm_earned = max_(
                    0.0,
                    farm_se
                    - form_7206_line_7(
                        person,
                        period,
                        farm_se,
                        other_line_5_profits=other_line_5_profits,
                    ),
                )
                partnership_earned = max_(
                    0.0,
                    partnership_se
                    - form_7206_line_7(
                        person,
                        period,
                        partnership_se,
                        other_line_5_profits=other_line_5_profits,
                    ),
                )
                s_corp_earned = max_(
                    0.0,
                    person("s_corp_shareholder_medicare_wages", period).astype(
                        np.float64
                    ),
                )
                best_earned = max_(
                    max_(schedule_c_earned, farm_earned),
                    max_(partnership_earned, s_corp_earned),
                )
                has_best = unspecified & (best_earned > 0)
                unspec_sc = has_best & (schedule_c_earned == best_earned)
                unspec_sf = has_best & ~unspec_sc & (farm_earned == best_earned)
                unspec_part = (
                    has_best
                    & ~unspec_sc
                    & ~unspec_sf
                    & (partnership_earned == best_earned)
                )
                unspec_scorp = (
                    has_best
                    & ~unspec_sc
                    & ~unspec_sf
                    & ~unspec_part
                    & (s_corp_earned == best_earned)
                )
                is_sc = is_sc | unspec_sc
                is_sf = is_sf | unspec_sf
                is_part = is_part | unspec_part
                is_scorp = is_scorp | unspec_scorp
            sehi_is_sc = np.asarray(is_sc, dtype=bool)
            sc_sehi_cap = max_(0.0, total_se_profit - sc_se_tax_f64 - pension_ald)
            sehi_capped_sc = (
                (~sehi_explicit)
                & sehi_is_sc
                & (total_se_profit > 0)
                & (sehi_ald > 0)
                & (
                    np.abs(sehi_ald - sc_sehi_cap)
                    <= 1e-3 * np.maximum(1.0, total_se_profit)
                )
            )
            if sehi_capped_sc.any():
                sehi_ald = where(sehi_capped_sc, sc_sehi_cap, sehi_ald)

            passive_partnership_share = np.clip(
                np.divide(
                    passive_se_income,
                    partnership_se,
                    out=np.zeros_like(partnership_se, dtype=np.float64),
                    where=partnership_se > 0,
                ),
                0.0,
                1.0,
            )
            partnership_64 = _normalize_f32_cents(partnership)
            s_corp_64 = _normalize_f32_cents(s_corp)
            combined_64 = _normalize_f32_cents(combined)
            rem_passive_signed = passive_qbi_64 - passive_se_signed
            rem_passive_pos = max_(0.0, rem_passive_signed)
            non_se_partnership_signed = partnership_64 - partnership_se_signed
            non_se_partnership_pos = max_(0.0, non_se_partnership_signed)
            non_se_partnership_neg = max_(0.0, -non_se_partnership_signed)
            s_corp_pos = max_(0.0, s_corp_64)
            s_corp_neg = max_(0.0, -s_corp_64)
            s_corp_denom = non_se_partnership_pos + s_corp_pos
            s_corp_neg_denom = non_se_partnership_neg + s_corp_neg
            comp_passive_s_corp_share = where(
                s_corp_pos > 0,
                np.clip(
                    np.divide(
                        rem_passive_pos,
                        s_corp_denom,
                        out=np.zeros_like(s_corp_denom, dtype=np.float64),
                        where=s_corp_denom > 0,
                    ),
                    0.0,
                    1.0,
                ),
                where(
                    (s_corp_neg > 0) & (rem_passive_signed < 0),
                    np.clip(
                        np.divide(
                            -rem_passive_signed,
                            s_corp_neg_denom,
                            out=np.zeros_like(s_corp_neg_denom, dtype=np.float64),
                            where=s_corp_neg_denom > 0,
                        ),
                        0.0,
                        1.0,
                    ),
                    0.0,
                ),
            )
            combined_non_se = combined_64 - partnership_se_signed
            direct_passive_s_corp_share = where(
                combined_non_se > 0,
                np.clip(
                    np.divide(
                        rem_passive_pos,
                        combined_non_se,
                        out=np.zeros_like(combined_non_se, dtype=np.float64),
                        where=combined_non_se > 0,
                    ),
                    0.0,
                    1.0,
                ),
                where(
                    (combined_non_se < 0) & (rem_passive_signed < 0),
                    np.clip(
                        np.divide(
                            -rem_passive_signed,
                            -combined_non_se,
                            out=np.zeros_like(combined_non_se, dtype=np.float64),
                            where=combined_non_se < 0,
                        ),
                        0.0,
                        1.0,
                    ),
                    0.0,
                ),
            )
            passive_s_corp_share = where(
                uses_components,
                comp_passive_s_corp_share,
                direct_passive_s_corp_share,
            )
            # Exact active share numerator/denominator for rational SEHI attribution
            part_act_den = where(partnership_se > 0, partnership_se, 0.0)
            part_act_num = where(
                partnership_se > 0,
                max_(0.0, partnership_se - passive_se_income),
                0.0,
            )
            comp_sc_den = where(
                s_corp_pos > 0,
                s_corp_denom,
                where(
                    (s_corp_neg > 0) & (rem_passive_signed < 0), s_corp_neg_denom, 0.0
                ),
            )
            comp_sc_pas = where(
                s_corp_pos > 0,
                rem_passive_pos,
                where(
                    (s_corp_neg > 0) & (rem_passive_signed < 0),
                    -rem_passive_signed,
                    0.0,
                ),
            )
            dir_sc_den = where(
                combined_non_se > 0,
                combined_non_se,
                where(
                    (combined_non_se < 0) & (rem_passive_signed < 0),
                    -combined_non_se,
                    0.0,
                ),
            )
            dir_sc_pas = where(
                combined_non_se > 0,
                rem_passive_pos,
                where(
                    (combined_non_se < 0) & (rem_passive_signed < 0),
                    -rem_passive_signed,
                    0.0,
                ),
            )
            sc_act_den = where(uses_components, comp_sc_den, dir_sc_den)
            sc_act_pas = where(uses_components, comp_sc_pas, dir_sc_pas)
            sc_act_num = where(sc_act_den > 0, max_(0.0, sc_act_den - sc_act_pas), 0.0)
            sehi_active_den = select(
                [is_part & part_in_qbi, is_scorp & qualified_pass_through],
                [part_act_den, sc_act_den],
                default=0.0,
            )
            sehi_active_num = select(
                [is_part & part_in_qbi, is_scorp & qualified_pass_through],
                [part_act_num, sc_act_num],
                default=0.0,
            )

            sc_sehi_non_sstb = where(
                total_se_profit > 0,
                where(se_non_sstb_qual, sehi_ald * sched_c_non_sstb_share, 0.0),
                sehi_ald * active_non_sstb_share,
            )
            sc_sehi_sstb = where(
                total_se_profit > 0,
                where(sstb_se_qual, sehi_ald * sched_c_sstb_share, 0.0),
                sehi_ald * active_sstb_share,
            )
            sehi_non_sstb = select(
                [is_sc, is_sf, is_part, is_scorp],
                [
                    sc_sehi_non_sstb,
                    where(farm_qual, sehi_ald, 0.0),
                    where(
                        part_in_qbi,
                        sehi_ald * (1.0 - passive_partnership_share),
                        0.0,
                    ),
                    where(
                        qualified_pass_through,
                        sehi_ald * (1.0 - passive_s_corp_share),
                        0.0,
                    ),
                ],
                default=sehi_ald * active_non_sstb_share,
            )
            sehi_sstb = select(
                [is_sc, is_sf, is_part, is_scorp],
                [sc_sehi_sstb, 0.0, 0.0, 0.0],
                default=sehi_ald * active_sstb_share,
            )
            passive_sehi = select(
                [is_part & part_in_qbi, is_scorp],
                [
                    sehi_ald * passive_partnership_share,
                    sehi_ald * passive_s_corp_share,
                ],
                default=0.0,
            )
            active_ded_non_sstb = active_ded_non_sstb + sehi_non_sstb
            active_ded_sstb = active_ded_sstb + sehi_sstb
            passive_deductions = passive_deductions + passive_sehi

    known_deductions = {
        "self_employment_tax_ald_person",
        "self_employed_pension_contribution_ald_person",
        "self_employed_health_insurance_ald_person",
    }
    for ded_var in p.deduction_definition:
        if ded_var not in known_deductions:
            other_ded = _deduction_f64(person, ded_var, period)
            active_ded_non_sstb = (
                active_ded_non_sstb + other_ded * active_non_sstb_share
            )
            active_ded_sstb = active_ded_sstb + other_ded * active_sstb_share

    computed_active_non_sstb = active_gross - active_ded_non_sstb
    computed_active_sstb = sstb_gross - active_ded_sstb

    # Compute the baseline QBI formula outputs in float32 so supplying an
    # unchanged calculated QBI amount preserves the exact component-level fix.
    orig_sstb_gross_f32 = sstb_se_raw * sstb_se_qual
    orig_pos_non_f32 = max_(0, orig_non_sstb_gross_f32)
    orig_pos_sstb_f32 = max_(0, orig_sstb_gross_f32)
    orig_pos_tot_f32 = orig_pos_non_f32 + orig_pos_sstb_f32
    orig_ded_f32 = add(person, period, p.deduction_definition)
    orig_non_share_f32 = np.divide(
        orig_pos_non_f32,
        orig_pos_tot_f32,
        out=np.zeros_like(orig_pos_tot_f32),
        where=orig_pos_tot_f32 > 0,
    )
    orig_sstb_share_f32 = np.divide(
        orig_pos_sstb_f32,
        orig_pos_tot_f32,
        out=np.zeros_like(orig_pos_tot_f32),
        where=orig_pos_tot_f32 > 0,
    )
    computed_orig_non_sstb_f32 = where(
        business_is_qualified,
        orig_non_sstb_gross_f32 - orig_ded_f32 * orig_non_share_f32,
        0,
    )
    computed_orig_sstb_f32 = orig_sstb_gross_f32 - orig_ded_f32 * orig_sstb_share_f32

    orig_ded_64 = np.zeros(person.count, dtype=np.float64)
    for ded_var in p.deduction_definition:
        orig_ded_64 = orig_ded_64 + _deduction_f64(person, ded_var, period)
    orig_pos_non_64 = max_(0.0, orig_non_sstb_gross_64)
    orig_pos_sstb_64 = max_(0.0, sstb_gross)
    orig_pos_tot_64 = orig_pos_non_64 + orig_pos_sstb_64
    orig_non_share_64 = np.divide(
        orig_pos_non_64,
        orig_pos_tot_64,
        out=np.zeros_like(orig_pos_tot_64),
        where=orig_pos_tot_64 > 0,
    )
    orig_sstb_share_64 = np.divide(
        orig_pos_sstb_64,
        orig_pos_tot_64,
        out=np.zeros_like(orig_pos_tot_64),
        where=orig_pos_tot_64 > 0,
    )
    computed_orig_non_sstb_64 = where(
        business_is_qualified,
        orig_non_sstb_gross_64 - orig_ded_64 * orig_non_share_64,
        0.0,
    )
    computed_orig_sstb_64 = sstb_gross - orig_ded_64 * orig_sstb_share_64

    qbi_explicit = _person_explicit_input_mask(
        person, "qualified_business_income", period
    )
    sstb_explicit = _person_explicit_input_mask(
        person, "sstb_qualified_business_income", period
    )
    qbi_reformed = (
        (not qbi_abolished)
        & (~qbi_explicit)
        & _has_reformed_formula(simulation, "qualified_business_income", period)
    )
    sstb_reformed = (
        (not sstb_abolished)
        & (~sstb_explicit)
        & _has_reformed_formula(simulation, "sstb_qualified_business_income", period)
    )

    def _eval_var_formula(sim_obj, var_name):
        var_obj = sim_obj.tax_benefit_system.get_variable(var_name)
        arr = sim_obj._run_formula(var_obj, sim_obj.person, period)
        if hasattr(sim_obj, "_cast_formula_result"):
            arr = sim_obj._cast_formula_result(arr, var_obj)
        return np.asarray(arr, dtype=np.float32)

    if qbi_reformed.any() and qbi_explicit.any():
        non_sstb_qbi_raw = where(
            qbi_reformed,
            _eval_var_formula(simulation, "qualified_business_income"),
            non_sstb_qbi_raw,
        )
    if sstb_reformed.any() and sstb_explicit.any():
        sstb_qbi_raw = where(
            sstb_reformed,
            _eval_var_formula(simulation, "sstb_qualified_business_income"),
            sstb_qbi_raw,
        )

    has_any_passive = (
        (np.asarray(passive_qbi) != 0)
        | (np.asarray(passive_estate_qbi) != 0)
        | (passive_only_abs != 0)
        | (passive_se_signed != 0)
        | (passive_deductions != 0)
    )
    reformed_branch_non_sstb = None
    reformed_branch_sstb = None
    reformed_branch_matches_base_non = np.zeros(person.count, dtype=bool)
    reformed_branch_matches_base_sstb = np.zeros(person.count, dtype=bool)
    if (qbi_reformed.any() or sstb_reformed.any()) and has_any_passive.any():
        from policyengine_us.tools.period_branch import get_override_branch

        ov_part = active_part_split
        ov_scorp = active_scorp_split
        estate_active = (
            where(
                estate_reformed,
                reformed_estate_active,
                _exact_cent_linear(
                    [(1, estate_raw), (-1, eff_passive_estate_qbi)], person.count
                ),
            )
            if reformed_estate_active is not None
            else _exact_cent_linear(
                [(1, estate_raw), (-1, eff_passive_estate_qbi)], person.count
            )
        )
        ov_map = {
            "farm_rent_income": np.zeros(person.count, dtype=np.float32),
            "rental_income": np.zeros(person.count, dtype=np.float32),
            "passive_partnership_s_corp_income": np.zeros(
                person.count, dtype=np.float32
            ),
            "passive_estate_income": np.zeros(person.count, dtype=np.float32),
            "partnership_s_corp_income": np.asarray(
                pass_through_active, dtype=np.float32
            ),
            "partnership_income": np.asarray(ov_part, dtype=np.float32),
            "s_corp_income": np.asarray(ov_scorp, dtype=np.float32),
            "estate_income": np.asarray(estate_active, dtype=np.float32),
            "eitc_passive_income_also_in_earned_income": np.zeros(
                person.count, dtype=np.float32
            ),
            "partnership_self_employment_net_earnings": np.asarray(
                active_partnership_se_signed, dtype=np.float32
            ),
        }
        if (passive_sehi != 0).any():
            ov_map["self_employed_health_insurance_ald_person"] = np.asarray(
                max_(0.0, sehi_ald - passive_sehi), dtype=np.float32
            )
        if (passive_se_tax != 0).any() and _person_explicit_input_mask(
            person, "self_employment_tax_ald_person", period
        ).any():
            ov_map["self_employment_tax_ald_person"] = np.asarray(
                max_(0.0, se_tax_ald - passive_se_tax), dtype=np.float32
            )
        reserved = set(simulation._get_visible_branch_names()) | set(
            simulation.branches
        )
        bname = "__qbi_active_reform_eval"
        suffix = 0
        while bname in reserved:
            suffix += 1
            bname = f"__qbi_active_reform_eval_{suffix}"
        ref_branch = get_override_branch(
            simulation, bname, period, ov_map, inherit_calculated=False
        )
        try:
            ref_person = ref_branch.person
            ref_non_gross_f32 = np.zeros(person.count, dtype=np.float32)
            for var in p.income_definition:
                ref_non_gross_f32 = ref_non_gross_f32 + ref_person(
                    var, period
                ) * ref_person(var + "_would_be_qualified", period)
            ref_sstb_gross_f32 = ref_person(
                "sstb_self_employment_income", period
            ) * ref_person("sstb_self_employment_income_would_be_qualified", period)
            ref_pos_non = max_(0, ref_non_gross_f32)
            ref_pos_sstb = max_(0, ref_sstb_gross_f32)
            ref_pos_tot = ref_pos_non + ref_pos_sstb
            ref_ded_f32 = add(ref_person, period, p.deduction_definition)
            ref_non_share = np.divide(
                ref_pos_non,
                ref_pos_tot,
                out=np.zeros_like(ref_pos_tot),
                where=ref_pos_tot > 0,
            )
            ref_sstb_share = np.divide(
                ref_pos_sstb,
                ref_pos_tot,
                out=np.zeros_like(ref_pos_tot),
                where=ref_pos_tot > 0,
            )
            ref_base_non_f32 = where(
                ref_person("business_is_qualified", period),
                ref_non_gross_f32 - ref_ded_f32 * ref_non_share,
                0,
            )
            ref_base_sstb_f32 = ref_sstb_gross_f32 - ref_ded_f32 * ref_sstb_share
            if qbi_reformed.any():
                ref_qbi_raw = (
                    _eval_var_formula(ref_branch, "qualified_business_income")
                    if qbi_explicit.any()
                    else ref_branch.calculate("qualified_business_income", period)
                )
                reformed_branch_non_sstb = _normalize_f32_cents(ref_qbi_raw)
                reformed_branch_matches_base_non = np.asarray(
                    ref_qbi_raw, dtype=np.float32
                ) == np.asarray(ref_base_non_f32, dtype=np.float32)
            if sstb_reformed.any():
                ref_sstb_raw = (
                    _eval_var_formula(ref_branch, "sstb_qualified_business_income")
                    if sstb_explicit.any()
                    else ref_branch.calculate("sstb_qualified_business_income", period)
                )
                reformed_branch_sstb = _normalize_f32_cents(ref_sstb_raw)
                reformed_branch_matches_base_sstb = np.asarray(
                    ref_sstb_raw, dtype=np.float32
                ) == np.asarray(ref_base_sstb_f32, dtype=np.float32)
        finally:
            simulation.branches.pop(bname, None)

    same_as_computed = (
        np.asarray(non_sstb_qbi_raw, dtype=np.float32)
        == np.asarray(computed_orig_non_sstb_f32, dtype=np.float32)
    ) | (
        np.asarray(non_sstb_qbi_raw, dtype=np.float32)
        == np.asarray(computed_orig_non_sstb_64, dtype=np.float32)
    )
    if qbi_abolished:
        active_non_sstb = np.zeros(person.count, dtype=np.float64)
        use_exact_non_sstb = np.zeros(person.count, dtype=bool)
    else:
        no_components = orig_non_sstb_abs == 0
        direct_override = (
            _exact_cent_linear(
                [
                    (1, non_sstb_qbi_raw),
                    (-1, passive_qbi),
                    (-1, eff_passive_estate_qbi),
                ],
                person.count,
            )
            + passive_deductions
        )
        delta_non_sstb = (
            _normalize_f32_cents(non_sstb_qbi_raw) - computed_orig_non_sstb_64
        )
        non_reformed_active = where(
            (~qbi_explicit) | same_as_computed,
            computed_active_non_sstb,
            where(
                no_components,
                direct_override,
                computed_active_non_sstb + delta_non_sstb,
            ),
        )
        reformed_active = (
            where(
                has_any_passive,
                reformed_branch_non_sstb,
                _normalize_f32_cents(non_sstb_qbi_raw),
            )
            if reformed_branch_non_sstb is not None
            else _normalize_f32_cents(non_sstb_qbi_raw)
        )
        ambig_deleg_non = (
            qbi_reformed
            & same_as_computed
            & ((~has_any_passive) | reformed_branch_matches_base_non)
            & (
                ~np.isclose(
                    reformed_active, computed_active_non_sstb, rtol=0.0, atol=1e-2
                )
            )
        )
        non_probe_ok = np.ones(person.count, dtype=bool)
        if ambig_deleg_non.any():
            from policyengine_us.tools.period_branch import get_override_branch

            pr_reserved = set(simulation._get_visible_branch_names()) | set(
                simulation.branches
            )
            pr_bname = "__qbi_deleg_probe"
            pr_suffix = 0
            while pr_bname in pr_reserved:
                pr_suffix += 1
                pr_bname = f"__qbi_deleg_probe_{pr_suffix}"
            probe_non_amt = np.asarray(
                where(
                    computed_active_non_sstb > 1_000.0,
                    computed_active_non_sstb,
                    1_000.0,
                ),
                dtype=np.float32,
            )
            pr_ov = {
                "business_is_qualified": np.ones(person.count, dtype=bool),
                "partnership_s_corp_income_would_be_qualified": np.ones(
                    person.count, dtype=bool
                ),
                "partnership_s_corp_income": probe_non_amt,
                "s_corp_income": probe_non_amt,
                "partnership_income": np.zeros(person.count, dtype=np.float32),
                "self_employment_income": np.zeros(person.count, dtype=np.float32),
                "farm_operations_income": np.zeros(person.count, dtype=np.float32),
                "farm_rent_income": np.zeros(person.count, dtype=np.float32),
                "rental_income": np.zeros(person.count, dtype=np.float32),
                "estate_income": np.zeros(person.count, dtype=np.float32),
                "self_employment_tax_ald_person": np.zeros(
                    person.count, dtype=np.float32
                ),
                "self_employed_pension_contribution_ald_person": np.zeros(
                    person.count, dtype=np.float32
                ),
                "self_employed_health_insurance_ald_person": np.zeros(
                    person.count, dtype=np.float32
                ),
            }
            pr_branch = get_override_branch(
                simulation, pr_bname, period, pr_ov, inherit_calculated=False
            )
            try:
                pr_val = (
                    _eval_var_formula(pr_branch, "qualified_business_income")
                    if qbi_explicit.any()
                    else np.asarray(
                        pr_branch.calculate("qualified_business_income", period),
                        dtype=np.float32,
                    )
                )
            finally:
                simulation.branches.pop(pr_bname, None)
            non_probe_ok = np.isclose(pr_val, probe_non_amt, atol=1e-2)
        delegating_non = (
            qbi_reformed
            & same_as_computed
            & non_probe_ok
            & ((~has_any_passive) | reformed_branch_matches_base_non)
        )
        active_non_sstb = where(
            qbi_reformed & (~delegating_non), reformed_active, non_reformed_active
        )
        use_exact_non_sstb = np.asarray(
            ((~qbi_explicit) | same_as_computed) & ((~qbi_reformed) | delegating_non),
            dtype=bool,
        )

    same_sstb = (
        np.asarray(sstb_qbi_raw, dtype=np.float32)
        == np.asarray(computed_orig_sstb_f32, dtype=np.float32)
    ) | (
        np.asarray(sstb_qbi_raw, dtype=np.float32)
        == np.asarray(computed_orig_sstb_64, dtype=np.float32)
    )
    if sstb_abolished:
        active_sstb = np.zeros(person.count, dtype=np.float64)
        use_exact_sstb = np.zeros(person.count, dtype=bool)
    else:
        no_sstb_components = np.abs(sstb_gross) == 0
        delta_sstb = _normalize_f32_cents(sstb_qbi_raw) - computed_orig_sstb_64
        non_reformed_sstb = where(
            (~sstb_explicit) | same_sstb,
            computed_active_sstb,
            where(
                no_sstb_components,
                _normalize_f32_cents(sstb_qbi_raw),
                computed_active_sstb + delta_sstb,
            ),
        )
        reformed_sstb = (
            where(
                has_any_passive,
                reformed_branch_sstb,
                _normalize_f32_cents(sstb_qbi_raw),
            )
            if reformed_branch_sstb is not None
            else _normalize_f32_cents(sstb_qbi_raw)
        )
        ambig_deleg_sstb = (
            sstb_reformed
            & same_sstb
            & ((~has_any_passive) | reformed_branch_matches_base_sstb)
            & (~np.isclose(reformed_sstb, computed_active_sstb, rtol=0.0, atol=1e-2))
        )
        sstb_probe_ok = np.ones(person.count, dtype=bool)
        if ambig_deleg_sstb.any():
            from policyengine_us.tools.period_branch import get_override_branch

            pr_reserved = set(simulation._get_visible_branch_names()) | set(
                simulation.branches
            )
            pr_bname = "__qbi_sstb_deleg_probe"
            pr_suffix = 0
            while pr_bname in pr_reserved:
                pr_suffix += 1
                pr_bname = f"__qbi_sstb_deleg_probe_{pr_suffix}"
            probe_sstb_amt = np.asarray(
                where(computed_active_sstb > 1_000.0, computed_active_sstb, 1_000.0),
                dtype=np.float32,
            )
            pr_ov = {
                "sstb_self_employment_income_would_be_qualified": np.ones(
                    person.count, dtype=bool
                ),
                "sstb_self_employment_income": probe_sstb_amt,
                "self_employment_tax_ald_person": np.zeros(
                    person.count, dtype=np.float32
                ),
                "self_employed_pension_contribution_ald_person": np.zeros(
                    person.count, dtype=np.float32
                ),
                "self_employed_health_insurance_ald_person": np.zeros(
                    person.count, dtype=np.float32
                ),
            }
            pr_branch = get_override_branch(
                simulation, pr_bname, period, pr_ov, inherit_calculated=False
            )
            try:
                pr_val = (
                    _eval_var_formula(pr_branch, "sstb_qualified_business_income")
                    if sstb_explicit.any()
                    else np.asarray(
                        pr_branch.calculate("sstb_qualified_business_income", period),
                        dtype=np.float32,
                    )
                )
            finally:
                simulation.branches.pop(pr_bname, None)
            sstb_probe_ok = np.isclose(pr_val, probe_sstb_amt, atol=1e-2)
        delegating_sstb = (
            sstb_reformed
            & same_sstb
            & sstb_probe_ok
            & ((~has_any_passive) | reformed_branch_matches_base_sstb)
        )
        active_sstb = where(
            sstb_reformed & (~delegating_sstb), reformed_sstb, non_reformed_sstb
        )
        use_exact_sstb = np.asarray(
            ((~sstb_explicit) | same_sstb) & ((~sstb_reformed) | delegating_sstb),
            dtype=bool,
        )

    exact_parts = {
        "se_tax_ald": se_tax_ald,
        "line_5": line_5,
        "active_non_sstb_se_profit": active_non_sstb_se_profit,
        "active_sstb_se_profit": active_sstb_se_profit,
        "se_tax_non_sstb": se_tax_non_sstb,
        "se_tax_sstb": se_tax_sstb,
        "pension_ald": pension_ald,
        "pension_capped_sc": pension_capped_sc,
        "pension_non_sstb": pension_non_sstb,
        "pension_sstb": pension_sstb,
        "sehi_ald": sehi_ald,
        "sehi_capped_sc": sehi_capped_sc,
        "sehi_non_sstb": sehi_non_sstb,
        "sehi_sstb": sehi_sstb,
        "sehi_is_sc": sehi_is_sc,
        "sehi_active_num": sehi_active_num,
        "sehi_active_den": sehi_active_den,
        "total_se_profit": total_se_profit,
        "pos_se_sum": pos_se_sum,
        "pos_se_non_sstb": where(se_non_sstb_qual, pos_se_non_sstb, 0.0),
        "pos_se_sstb": where(sstb_se_qual, pos_se_sstb, 0.0),
        "positive_active_non_sstb": positive_active_non_sstb,
        "positive_active_sstb": positive_sstb,
        "positive_active_total": positive_active_total,
        "active_non_sstb_share": active_non_sstb_share,
        "active_sstb_share": active_sstb_share,
        "use_exact_non_sstb": use_exact_non_sstb,
        "use_exact_sstb": use_exact_sstb,
    }
    return active_non_sstb, active_sstb, exact_parts
