from policyengine_us.model_api import *
from policyengine_us.tools.ltss_inputs import ltss_formula_returned_none
from policyengine_us.tools.ltss_mn_inputs import (
    SPARSE_EXPLICIT_MARKER_MAP,
    _is_var_reformed,
)


def sources_added_to_entered_ssi_unearned_income(
    person, period: Period, parameters
) -> list:
    """
    Returns the sources the long-term care screen adds to an entered
    ssi_unearned_income: the ones SSI excludes, interest and dividends since
    July 2004 (42 U.S.C. 1382a(b)(23), 20 CFR 416.1124(c)(22)).

    An entered amount is SSI's unearned income, which leaves those sources
    out. Each state's long-term care rule decides whether they count, so the
    screen adds them to the entered amount as it sums them by source.

    Returns an empty list when the amount is not entered for the year, and
    when a reform changes ssi_unearned_income or SSI's source lists, which
    keep the treatment they had.
    """
    simulation = getattr(person, "simulation", None)
    if simulation is None:
        return []
    holder = person.get_holder("ssi_unearned_income")
    branch_name = getattr(simulation, "branch_name", "default")
    if holder is None or period not in holder.get_input_periods(
        branch_name=branch_name
    ):
        return []
    income = parameters(period).gov.ssa.ssi.income
    sources = list(income.sources.unearned)
    excluded = list(income.exclusions.unearned_sources)
    system = simulation.tax_benefit_system
    from policyengine_us.system import system as baseline_system

    if system is not baseline_system:
        variable = system.variables.get("ssi_unearned_income")
        baseline_variable = baseline_system.variables.get("ssi_unearned_income")
        baseline_income = baseline_system.get_parameters_at_instant(
            period
        ).gov.ssa.ssi.income
        if (
            variable is None
            or baseline_variable is None
            or _is_var_reformed(system, "ssi_unearned_income", period_obj=period)
            or variable.definition_period != baseline_variable.definition_period
            or sources != list(baseline_income.sources.unearned)
            or excluded != list(baseline_income.exclusions.unearned_sources)
        ):
            return []
    return [source for source in excluded if source not in sources]


def entered_ssi_unearned_income_mask(person, year):
    """Identify the people with an annual SSI unearned income input."""
    n_people = person.count
    sim = getattr(person, "simulation", None)
    branch_name = getattr(sim, "branch_name", "default")
    var_name = "ssi_unearned_income"
    holder = person.get_holder(var_name) if sim is not None else None
    if holder is None or year not in holder.get_input_periods(branch_name=branch_name):
        return np.zeros(n_people, dtype=bool)
    arr = holder.get_array(year, branch_name=branch_name)
    arr_np = (
        np.asarray(arr, dtype=np.float64)
        if arr is not None
        else np.zeros(n_people, dtype=np.float64)
    )
    cur = sim
    anc_branches = []
    while cur is not None:
        b = getattr(cur, "branch_name", "default")
        if b not in anc_branches:
            anc_branches.append(b)
        cur = getattr(cur, "parent_branch", None)
    for anc_b in anc_branches:
        if (
            anc_b != "default"
            and holder._get_array_from_storage(year, anc_b) is not None
        ):
            return np.ones(n_people, dtype=bool)
    recorded_set = getattr(holder, "_ltss_set_inputs", None)
    if recorded_set:
        for anc_b in anc_branches:
            if (anc_b, year) in recorded_set:
                return np.ones(n_people, dtype=bool)
    sit_people = (
        sim.situation_input.get("people", {})
        if isinstance(getattr(sim, "situation_input", None), dict)
        else {}
    )
    person_ids = list(getattr(person, "ids", ()))
    if len(person_ids) == n_people and sit_people:
        from policyengine_core import periods as pe_periods

        default_in_p = None
        raw_def = getattr(sim, "default_input_period", None)
        if raw_def is not None:
            try:
                default_in_p = pe_periods.period(str(raw_def))
            except Exception:
                default_in_p = None
        base_keys = list(sit_people.keys())
        n_base = len(base_keys)
        is_axes_expanded = (
            n_base > 0
            and n_people >= n_base
            and n_people % n_base == 0
            and all(
                person_ids[i] == f"{base_keys[i % n_base]}{i // n_base}"
                for i in range(n_people)
            )
        )
        mask = np.zeros(n_people, dtype=bool)
        any_sit = False
        for idx, pid in enumerate(person_ids):
            orig_pid = base_keys[idx % n_base] if is_axes_expanded else pid
            p_data = sit_people.get(orig_pid)
            if not isinstance(p_data, dict) or var_name not in p_data:
                continue
            v_in = p_data.get(var_name)
            if v_in is None:
                continue
            if isinstance(v_in, dict):
                for k, val in v_in.items():
                    if val is None:
                        continue
                    try:
                        pk = pe_periods.period(str(k))
                    except Exception:
                        continue
                    if pk == year or (
                        pk.unit == YEAR and pk.start.year == year.start.year
                    ):
                        mask[idx] = True
                        any_sit = True
                        break
            elif default_in_p is not None and (
                default_in_p == year
                or (
                    default_in_p.unit == YEAR
                    and default_in_p.start.year == year.start.year
                )
            ):
                mask[idx] = True
                any_sit = True
        if is_axes_expanded:
            axes = sim.situation_input.get("axes")
            if isinstance(axes, (list, tuple)):
                for ax_group in axes:
                    if not isinstance(ax_group, (list, tuple)):
                        continue
                    for ax in ax_group:
                        if isinstance(ax, dict) and ax.get("name") == var_name:
                            ax_p_raw = ax.get("period") or raw_def
                            try:
                                ax_p = pe_periods.period(str(ax_p_raw))
                            except Exception:
                                ax_p = None
                            if ax_p is not None and (
                                ax_p == year
                                or (
                                    ax_p.unit == YEAR
                                    and ax_p.start.year == year.start.year
                                )
                            ):
                                ax_idx = int(ax.get("index", 0))
                                if 0 <= ax_idx < n_base:
                                    mask[ax_idx::n_base] = True
                                    any_sit = True
        if any_sit:
            omitted = ~mask
            default_val = holder.variable.default_value
            if np.any(omitted) and np.any(arr_np[omitted] != default_val):
                return np.ones(n_people, dtype=bool)
            return mask
        return np.ones(n_people, dtype=bool)
    arr_f32 = (
        np.asarray(arr, dtype=np.float32)
        if arr is not None
        else np.zeros(n_people, dtype=np.float32)
    )
    return (arr_f32 != 0.0) | (~np.signbit(arr_f32))


def ltss_reported_unearned_income(
    person, period, var_name, *, assessment_month_only=False
):
    """Read a monthly income report using the same scope as the LTSS components."""
    raw_values = person(var_name, period)
    state = person.household("state_code", period)
    states = state.possible_values
    batch4_state = (state == states.AZ) | (state == states.TN) | (state == states.NM)
    sim = getattr(person, "simulation", None)
    branch_name = (
        getattr(sim, "branch_name", "default") if sim is not None else "default"
    )
    holder = person.get_holder(var_name) if sim is not None else None
    if sim is not None:
        v_obj = sim.tax_benefit_system.variables.get(var_name)
        if v_obj is not None and (
            (
                v_obj.get_formula(period) is not None
                and not ltss_formula_returned_none(sim, holder, period)
            )
            or (
                v_obj.get_formula(period) is None
                and (
                    getattr(v_obj, "adds", None) is not None
                    or getattr(v_obj, "subtracts", None) is not None
                )
            )
        ):
            return raw_values
    in_ps = (
        holder.get_input_periods(branch_name=branch_name) if holder is not None else ()
    )
    if period in in_ps or period.this_year in in_ps:
        return raw_values
    return where(
        batch4_state | assessment_month_only,
        np.full_like(raw_values, -1.0, dtype=np.float64),
        raw_values,
    )


def annualized_ltss_unearned_source(
    person, period, source, annual_amount, recover_cents
):
    """Express the monthly receipt on the same scale as the annual SSI subtotal."""
    annual_amount = np.maximum(annual_amount, 0.0)
    reports = {
        "interest_income": "medicaid_ltss_reported_interest_income",
        "dividend_income": "medicaid_ltss_reported_dividend_income",
    }
    if source not in reports:
        return annual_amount
    reported = recover_cents(
        ltss_reported_unearned_income(
            person, period, reports[source], assessment_month_only=True
        )
    )
    # A direct component input overrides the report for its own person and month.
    component = f"medicaid_ltss_{source}"
    sim = getattr(person, "simulation", None)
    if sim is not None and component in sim.tax_benefit_system.variables:
        branch_name = getattr(sim, "branch_name", "default")
        holder = person.get_holder(component)
        if period in holder.get_input_periods(branch_name=branch_name):
            explicit = True
            marker_name = SPARSE_EXPLICIT_MARKER_MAP[component]
            if marker_name in sim.tax_benefit_system.variables:
                marker_holder = person.get_holder(marker_name)
                if period in marker_holder.get_input_periods(branch_name=branch_name):
                    explicit = person(marker_name, period)
            direct = recover_cents(holder.get_array(period, branch_name=branch_name))
            reported = where(explicit, np.maximum(direct, 0.0), reported)
    return where(
        reported == -1,
        annual_amount,
        np.maximum(reported, 0.0) * MONTHS_IN_YEAR,
    )
