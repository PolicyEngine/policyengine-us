from policyengine_core import periods
from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_earned_income_limit import (
    form_7206_line_7,
)


def _is_f32_cent(values):
    arr64 = np.asarray(values, dtype=np.float64)
    rounded = np.round(arr64, 2)
    return rounded.astype(np.float32) == np.asarray(values, dtype=np.float32)


def _normalize_f32_cents(values):
    """Recover exact cent values from float32 storage without altering sub-cent inputs."""
    arr64 = np.asarray(values, dtype=np.float64)
    return np.where(_is_f32_cent(values), np.round(arr64, 2), arr64)


def _exact_cent_linear(terms):
    """Evaluate a signed sum of arrays in exact integer cents when all terms are cent-exact."""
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


def _visible_input_branch(simulation, variable_name, period):
    period = to_period(period)
    holder = simulation.get_holder(variable_name)
    if holder.variable.is_neutralized:
        return None
    stored_keys = set(holder.get_known_branch_periods())
    input_keys = getattr(simulation, "_user_input_keys", set())
    for branch_name in simulation._get_visible_branch_names():
        if (branch_name, period) in stored_keys:
            if (variable_name, branch_name, period) in input_keys:
                return branch_name
            return None
    return None


def _entry_covers_period(raw_entry, target_period, default_period):
    if raw_entry is None:
        return False
    if isinstance(raw_entry, dict):
        for key, value in raw_entry.items():
            if value is None:
                continue
            try:
                key_period = periods.period(key)
            except (TypeError, ValueError):
                continue
            if (
                key_period == target_period
                or (
                    key_period.start <= target_period.start
                    and key_period.stop >= target_period.stop
                )
                or (
                    key_period.size == 1
                    and key_period.start.year == target_period.start.year
                )
            ):
                return True
        return False
    if default_period is not None:
        try:
            key_period = periods.period(default_period)
            return key_period.start.year == target_period.start.year
        except (TypeError, ValueError):
            return False
    return False


def _person_input_supplied_mask(person, period, variable_name, values):
    """Distinguish explicit-zero inputs from omitted entries per person."""
    simulation = person.simulation
    period = to_period(period)
    branch_name = _visible_input_branch(simulation, variable_name, period)
    if branch_name is None:
        return np.zeros(person.count, dtype=bool)
    if branch_name != "default":
        return np.ones(person.count, dtype=bool)

    root = simulation
    while getattr(root, "parent_branch", None) is not None:
        root = root.parent_branch
    situation = getattr(root, "situation_input", None)
    if not isinstance(situation, dict):
        situation = getattr(root, "_ltss_builder_input", None)
    if not isinstance(situation, dict):
        return np.ones(person.count, dtype=bool)

    # An axis on this variable populates every expanded person.
    for group in situation.get("axes") or ():
        for axis in group:
            if axis.get("name") == variable_name:
                axis_period = axis.get("period", root.default_calculation_period)
                if _entry_covers_period(
                    {axis_period: 0}, period, root.default_calculation_period
                ):
                    return np.ones(person.count, dtype=bool)

    people = situation.get("people")
    if not isinstance(people, dict) or not people:
        return np.ones(person.count, dtype=bool)

    default_period = root.default_calculation_period
    people_by_str = {str(pid): pdata for pid, pdata in people.items()}
    people_list = list(people.values())
    has_axes = bool(situation.get("axes"))
    mask = np.zeros(person.count, dtype=bool)
    ids = person.ids
    for idx in range(person.count):
        pid = ids[idx]
        pdata = people.get(pid)
        if pdata is None:
            pdata = people_by_str.get(str(pid))
        if (
            pdata is None
            and has_axes
            and len(people_list) > 0
            and person.count % len(people_list) == 0
        ):
            pdata = people_list[idx % len(people_list)]
        if isinstance(pdata, dict) and variable_name in pdata:
            if _entry_covers_period(pdata[variable_name], period, default_period):
                mask[idx] = True
    # If no person in the original situation supplied this variable for the
    # period, the input must have been added via set_input afterward.
    if not mask.any():
        return np.ones(person.count, dtype=bool)
    # Preserve any non-zero values written after situation construction.
    return mask | (np.asarray(values) != 0)


def _owners_draw_other_line_5_profits(person, period, parameters):
    tbs = person.simulation.tax_benefit_system
    if "owners_draw_niit_exclusion" not in tbs.variables:
        return 0
    try:
        draw = parameters(period).gov.contrib.ssa.owners_draw
        if draw.in_effect and period.start.year >= draw.start_year:
            return where(
                draw.half_seca_deduction,
                person("owners_draw_niit_exclusion", period),
                0,
            )
    except Exception:
        pass
    return 0


class qualified_business_income_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Qualified business income deduction for tax unit"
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
            filing_status = tax_unit("filing_status", period)
            excess = max_(0, taxinc_less_qbid - p.phase_out.start[filing_status])
            length = p.phase_out.length[filing_status]
            reduction = np.divide(
                excess, length, out=np.ones_like(excess, dtype=float), where=length > 0
            )
            applicable_rate = 1 - min_(1, reduction)
            qualified_pass_through = (
                person("business_is_qualified", period)
                & person("partnership_s_corp_income_would_be_qualified", period)
                & ("partnership_s_corp_income" in p.income_definition)
            )
            passive_qbi = where(
                qualified_pass_through,
                person("passive_partnership_s_corp_income", period),
                0,
            )
            active_qbi = person("qualified_business_income", period)
            active_sstb_qbi = person("sstb_qualified_business_income", period)
            has_passive_activity = (passive_qbi != 0) | (
                qualified_pass_through
                & (person("eitc_passive_income_also_in_earned_income", period) > 0)
                & (person("partnership_self_employment_net_earnings", period) > 0)
            )
            if has_passive_activity.any():
                active_qbi, active_sstb_qbi = exclude_passive_pass_through_qbi(
                    person,
                    period,
                    parameters,
                    p,
                    passive_qbi,
                    active_qbi,
                    active_sstb_qbi,
                    has_passive_activity,
                )
            legacy_sstb = person("business_is_sstb", period)
            non_sstb = where(legacy_sstb, 0, active_qbi)
            sstb = active_sstb_qbi + where(legacy_sstb, active_qbi, 0)
            total_active_qbi = tax_unit.sum(
                (non_sstb + sstb * tax_unit.project(applicable_rate)) * filer
            )
            floor = p.deduction_floor.amount.calc(total_active_qbi)
            return max_(pre_floor_qbid, floor)
        return pre_floor_qbid


def exclude_passive_pass_through_qbi(
    person,
    period,
    parameters,
    p,
    passive_qbi,
    non_sstb_qbi,
    sstb_qbi,
    has_passive_activity,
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
    uses_components = np.asarray(combined, dtype=np.float32) == np.asarray(
        partnership, dtype=np.float32
    ) + np.asarray(s_corp, dtype=np.float32)
    pass_through_active = where(
        uses_components,
        _exact_cent_linear([(1, partnership), (1, s_corp), (-1, passive_qbi)]),
        _exact_cent_linear([(1, combined), (-1, passive_qbi)]),
    )
    pass_through = where(
        uses_components,
        _exact_cent_linear([(1, partnership), (1, s_corp)]),
        _normalize_f32_cents(combined),
    )
    passive_qbi_64 = _normalize_f32_cents(passive_qbi)
    other_terms = []
    other_gross = np.zeros(person.count, dtype=np.float64)
    for var in p.income_definition:
        if var != "partnership_s_corp_income":
            term = where(
                person(var + "_would_be_qualified", period),
                person(var, period),
                0.0,
            )
            other_terms.append((1, term))
            other_gross = other_gross + _normalize_f32_cents(term)
    active_gross = _exact_cent_linear([(1, pass_through_active)] + other_terms)
    sstb_gross = _normalize_f32_cents(
        person("sstb_self_employment_income", period)
    ) * person("sstb_self_employment_income_would_be_qualified", period)
    positive_sstb = max_(0.0, sstb_gross)

    # Allocate active deductions across positive active non-SSTB and SSTB
    # income only, so passive losses or gains do not distort active shares.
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

    deductions = add(person, period, p.deduction_definition).astype(np.float64)
    partnership_se = max_(
        0.0, person("partnership_self_employment_net_earnings", period)
    )
    overlap_name = "eitc_passive_income_also_in_earned_income"
    overlap_values = person(overlap_name, period)
    overlap_supplied = _person_input_supplied_mask(
        person, period, overlap_name, overlap_values
    )
    passive_se_income = where(
        overlap_supplied,
        max_(0.0, overlap_values),
        max_(0.0, passive_qbi),
    )
    passive_se_income = where(
        has_passive_activity, min_(partnership_se, passive_se_income), 0.0
    )

    other_line_5_profits = _owners_draw_other_line_5_profits(person, period, parameters)

    passive_se_tax_deduction = np.zeros(person.count, dtype=np.float64)
    if "self_employment_tax_ald_person" in p.deduction_definition:
        passive_se_tax_deduction = np.asarray(
            form_7206_line_7(
                person,
                period,
                passive_se_income,
                other_line_5_profits=other_line_5_profits,
            ),
            dtype=np.float64,
        )

    passive_sehi_deduction = np.zeros(person.count, dtype=np.float64)
    if (
        "self_employed_health_insurance_ald_person" in p.deduction_definition
        and (passive_se_income > 0).any()
    ):
        plan_business = person("self_employed_health_insurance_plan_business", period)
        businesses = plan_business.possible_values
        is_partnership_plan = plan_business == businesses.PARTNERSHIP
        unspecified = plan_business == businesses.UNSPECIFIED
        if unspecified.any():
            schedule_c_profit = max_(
                0.0, person("total_self_employment_income", period)
            )
            farm_profit = max_(0.0, person("farm_operations_income", period))
            retirement_plan_deduction = person(
                "self_employed_pension_contribution_ald_person", period
            )
            schedule_c_earned = max_(
                0.0,
                schedule_c_profit
                - form_7206_line_7(
                    person,
                    period,
                    schedule_c_profit,
                    other_line_5_profits=other_line_5_profits,
                )
                - retirement_plan_deduction,
            )
            farm_earned = max_(
                0.0,
                farm_profit
                - form_7206_line_7(
                    person,
                    period,
                    farm_profit,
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
                0.0, person("s_corp_shareholder_medicare_wages", period)
            )
            best_other = max_(max_(schedule_c_earned, farm_earned), s_corp_earned)
            is_partnership_plan = is_partnership_plan | (
                unspecified & (partnership_earned > best_other)
            )
        passive_partnership_share = np.divide(
            passive_se_income,
            partnership_se,
            out=np.zeros_like(partnership_se, dtype=np.float64),
            where=partnership_se > 0,
        )
        passive_sehi_deduction = where(
            is_partnership_plan,
            person("self_employed_health_insurance_ald_person", period).astype(
                np.float64
            )
            * passive_partnership_share,
            0.0,
        )

    passive_deductions = passive_se_tax_deduction + passive_sehi_deduction
    active_deductions = max_(0.0, deductions - passive_deductions)

    if qbi_abolished:
        active_non_sstb = np.zeros(person.count, dtype=np.float64)
    elif supplied("qualified_business_income"):
        positive_orig_non_sstb = max_(0.0, pass_through + other_gross)
        positive_orig_total = positive_orig_non_sstb + positive_sstb
        orig_non_sstb_share = np.divide(
            positive_orig_non_sstb,
            positive_orig_total,
            out=where(positive_sstb == 0, 1.0, 0.0),
            where=positive_orig_total > 0,
        )
        active_non_sstb = (
            _exact_cent_linear([(1, non_sstb_qbi), (-1, passive_qbi)])
            + passive_deductions * orig_non_sstb_share
        )
    else:
        active_non_sstb = active_gross - active_deductions * active_non_sstb_share

    if sstb_abolished:
        active_sstb = np.zeros(person.count, dtype=np.float64)
    elif supplied("sstb_qualified_business_income"):
        active_sstb = _normalize_f32_cents(sstb_qbi)
    else:
        active_sstb = sstb_gross - active_deductions * active_sstb_share

    return (
        where(has_passive_activity, active_non_sstb, non_sstb_qbi),
        where(has_passive_activity, active_sstb, sstb_qbi),
    )
