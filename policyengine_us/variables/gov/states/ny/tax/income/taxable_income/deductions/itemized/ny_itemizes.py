from policyengine_core.holders.helpers import get_stored_input
from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
    _is_linked_marital_pair,
    _tax_unit_explicit_input_mask,
)

# The State and City tax the election can move. Tax before refundable
# credits is tax before credits less the non-refundable credits, which tax
# before credits caps.
TAXES_THE_ELECTION_MOVES = [
    "ny_income_tax_before_refundable_credits",
    "nyc_income_tax_before_refundable_credits",
]
# The refundable credits that follow the election, split by jurisdiction so
# the Yonkers resident surcharge applies only to New York State net tax.
STATE_CREDITS_THE_ELECTION_MOVES = [
    # The tuition credit depends on the deduction and tuition elections.
    "ny_college_tuition_credit",
]
CITY_CREDITS_THE_ELECTION_MOVES = [
    # The school tax credit's rate reduction amount is a schedule of City
    # taxable income; also include its component variables in case a reform
    # lists them directly in gov.local.ny.nyc.tax.income.credits.refundable.
    "nyc_school_tax_credit",
    "nyc_school_tax_credit_fixed_amount",
    "nyc_school_tax_credit_rate_reduction_amount",
    # The City income tax elimination credit is a share of City tax before
    # refundable credits, less the City EITC and child care credit.
    "nyc_income_tax_elimination_credit",
]
CREDITS_THE_ELECTION_MOVES = (
    STATE_CREDITS_THE_ELECTION_MOVES + CITY_CREDITS_THE_ELECTION_MOVES
)
# The New York EITC is reduced by the household credit allowed, which tax
# before credits caps, and the supplemental EITC is a share of the EITC. The
# election moves them only where it moves the household credit allowed.
EITCS_THE_ELECTION_MOVES = ["ny_eitc", "ny_supplemental_eitc"]


def _unique_ny_branch_name(simulation, base_name: str) -> str:
    """Return a collision-free temporary branch name for NY comparisons."""
    reserved = set(simulation._get_visible_branch_names()) | set(simulation.branches)
    for pop in simulation.populations.values():
        for holder in pop._holders.values():
            for storage in (
                getattr(holder, "_memory_storage", None),
                getattr(holder, "_disk_storage", None),
            ):
                if storage is None:
                    continue
                arrays = getattr(storage, "_arrays", None)
                if isinstance(arrays, dict):
                    for key in arrays:
                        if isinstance(key, str) and ":" in key:
                            reserved.add(key.split(":", 1)[0])
                elif hasattr(storage, "get_known_branch_periods"):
                    try:
                        for bname, _p in storage.get_known_branch_periods():
                            reserved.add(bname)
                    except Exception:
                        pass
    branch_name = base_name
    suffix = 0
    while branch_name in reserved:
        suffix += 1
        branch_name = f"{base_name}_{suffix}"
    return branch_name


def get_ny_itemization_branch(tax_unit, period, itemizes: bool, extra_overrides=None):
    """Calculate the tax under a hypothetical New York election on an isolated branch."""
    # Before 2018, federal itemization depends on NYC tax under the proposed
    # election. Apply the hypothetical election before testing federal
    # eligibility. Both branches inherit any supplied deduction amount.
    simulation = tax_unit.simulation
    branch_name = _unique_ny_branch_name(
        simulation, "__ny_itemizing" if itemizes else "__ny_not_itemizing"
    )
    overrides = {
        "ny_itemized_election_applies": np.full(tax_unit.count, itemizes, dtype=bool)
    }
    if extra_overrides:
        overrides.update(extra_overrides)
    try:
        branch = get_override_branch(simulation, branch_name, period, overrides)
    except BaseException:
        simulation.branches.pop(branch_name, None)
        raise
    return branch_name, branch


def release_ny_itemization_branch(simulation, name: str | None, branch):
    """Release an isolated temporary NY comparison branch."""
    if name is None:
        return
    if branch is None:
        simulation.branches.pop(name, None)
    elif branch is not simulation and simulation.branches.get(name) is branch:
        del simulation.branches[name]


def federal_itemization_eligibility(tax_unit, period, itemizing):
    """Return pre-2018 federal itemization eligibility (IRC § 63(c)(6)(A)
    spouse propagation is applied natively via ``separate_filer_itemizes``)."""
    return itemizing.calculate("tax_unit_itemizes", period)


def coordinated_spouse_heads(tax_unit, period, elects):
    person = tax_unit.members
    no_spouses = np.zeros(person.count, dtype=bool)
    filing_status = tax_unit("filing_status", period)
    separate = filing_status == filing_status.possible_values.SEPARATE
    hoh = filing_status == filing_status.possible_values.HEAD_OF_HOUSEHOLD
    if not ((separate | hoh) & elects).any():
        return no_spouses

    head = person("is_tax_unit_head", period)
    in_ny = person.household("state_code", period) == StateCode.NY
    separate_head = head & tax_unit.project(separate)
    hoh_head = head & tax_unit.project(hoh)
    pair_head = separate_head | hoh_head
    explicit_req = _tax_unit_explicit_input_mask(
        tax_unit, "ny_tax_unit_is_required_to_file", period
    )
    ny_relevant = in_ny | tax_unit.project(explicit_req)
    marital_unit = person.marital_unit
    couple = (
        _is_linked_marital_pair(person)
        & (marital_unit.sum(pair_head) == 2)
        & marital_unit.any(pair_head & ny_relevant)
    )
    linked_heads = pair_head & couple
    if not linked_heads.any():
        return linked_heads

    # Evaluate ny_tax_unit_is_required_to_file on an isolated non-itemizing
    # override branch so its AMT check (which depends on federal SALT -> NYC
    # tax -> ny_deductions / ny_itemizes) never re-enters ny_itemizes or
    # coordinated_spouse_heads, cannot trigger a CycleError, and never touches
    # any caller-owned pre-existing branch (including ``ny_not_itemizing``).
    if explicit_req.all():
        required = tax_unit("ny_tax_unit_is_required_to_file", period)
    else:
        simulation = tax_unit.simulation
        branch_name = _unique_ny_branch_name(simulation, "__ny_coord_not_itemizing")
        branch = None
        try:
            branch = get_override_branch(
                simulation,
                branch_name,
                period,
                {"ny_itemized_election_applies": np.zeros(tax_unit.count, dtype=bool)},
            )
            required = branch.calculate("ny_tax_unit_is_required_to_file", period)
        finally:
            release_ny_itemization_branch(simulation, branch_name, branch)
    required_heads = linked_heads & tax_unit.project(required)
    return linked_heads & (marital_unit.sum(required_heads) == 2)


def require_matching_spouse_elections(tax_unit, elects, spouse_heads):
    if not spouse_heads.any():
        return elects

    electing_heads = spouse_heads & tax_unit.project(elects)
    marital_unit = tax_unit.members.marital_unit
    split = marital_unit.sum(electing_heads) != 2
    return elects & ~tax_unit.any(spouse_heads & split)


def _has_stored_input(simulation, variable_name, period):
    """Return True if ``variable_name`` has a stored input at ``period`` on a visible branch."""
    holder = simulation.get_holder(variable_name)
    if holder is None:
        return False
    visible = (
        simulation._get_visible_branch_names()
        if hasattr(simulation, "_get_visible_branch_names")
        else (getattr(simulation, "branch_name", "default"),)
    )
    return any(get_stored_input(holder, period, bn) is not None for bn in visible)


def tax_the_election_moves(
    branch,
    period,
    state_credits,
    city_credits,
    yonkers_rate=0.0,
    ny_tax_fixed=False,
    nyc_tax_fixed=False,
):
    """
    The New York State, City, and Yonkers resident surcharge tax in ``branch``
    that the election can move: tax before refundable credits, less active
    refundable credits (including the college tuition credit, EITC when the
    capped household credit moves, and Empire State child credits when a
    comparing return has dependents), with the Yonkers resident surcharge
    applied per tax unit to State net tax when active and not overridden.
    """
    if ny_tax_fixed:
        state_net = np.zeros(branch.tax_unit.count, dtype=float)
    else:
        state_tax = branch.calculate("ny_income_tax_before_refundable_credits", period)
        state_credit_sum = sum(branch.calculate(name, period) for name in state_credits)
        ny_ref_v = getattr(
            getattr(branch, "tax_benefit_system", None), "variables", {}
        ).get("ny_refundable_credits")
        ny_ref_def_for = getattr(ny_ref_v, "defined_for", None)
        if ny_ref_def_for is not None and state_credits:
            ny_ref_elig = (
                branch.calculate(ny_ref_def_for, period, map_to="tax_unit") > 0
            )
            state_credit_sum = where(ny_ref_elig, state_credit_sum, 0)
        state_net = state_tax - state_credit_sum
        if yonkers_rate:
            in_yonkers = branch.tax_unit.household("in_yonkers", period)
            state_net = state_net * where(in_yonkers, 1 + yonkers_rate, 1)
    if nyc_tax_fixed:
        city_net = np.zeros(branch.tax_unit.count, dtype=float)
    else:
        city_tax = branch.calculate("nyc_income_tax_before_refundable_credits", period)
        city_credit_sum = sum(branch.calculate(name, period) for name in city_credits)
        nyc_ref_v = getattr(
            getattr(branch, "tax_benefit_system", None), "variables", {}
        ).get("nyc_refundable_credits")
        nyc_ref_def_for = getattr(nyc_ref_v, "defined_for", None)
        if nyc_ref_def_for is not None and city_credits:
            nyc_ref_elig = (
                branch.calculate(nyc_ref_def_for, period, map_to="tax_unit") > 0
            )
            city_credit_sum = where(nyc_ref_elig, city_credit_sum, 0)
        city_net = city_tax - city_credit_sum
    return state_net + city_net


class ny_itemizes(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Itemizes New York deductions"
    documentation = (
        "Whether the tax unit elects to itemize on its New York return. "
        "Before 2018, only federal itemizers may elect. Outside New York City, "
        "an uncoordinated return elects when itemized deductions exceed the "
        "standard deduction; in New York City, any eligible filer may elect "
        "when itemizing lowers combined State and City tax (including through "
        "the City school tax credit). For City residents and filers with "
        "tuition expenses, compare State and City tax under both elections. "
        "On a tie, filers with tuition or without itemized deductions exceeding "
        "standard take the standard deduction. When both linked spouses must "
        "file separate New York returns, both must make the same election, "
        "comparing their combined State and City tax whenever either spouse "
        "has itemized deductions below standard, lives in New York City, or "
        "has college tuition expenses."
    )
    definition_period = YEAR
    reference = (
        "https://www.nysenate.gov/legislation/laws/TAX/613",
        # N.Y. Tax Law 615(a), current text (supports the 2018 rule), and
        # 615(d)(4), where the Legislature allows no college tuition itemized
        # deduction to a filer who claims the college tuition credit.
        "https://legislation.nysenate.gov/pdf/laws/TAX615",
        # L.2018 ch. 59, Part JJ, sections 3 and 7: the Legislature amends
        # 615(a) for taxable years from 2018 (supports both rules).
        # PDF pages 42-43
        "https://legislation.nysenate.gov/pdf/bills/2017/S7509C#page=42",
        # 2017 Form IT-201 instructions, line 34 (supports the 2017 rule).
        "https://www.tax.ny.gov/pdf/2017/inc/it201i_2017.pdf#page=20",
        # 2018 Form IT-201 instructions, p. 21 (election allowed even when
        # itemized deductions do not exceed standard if total tax is lower).
        "https://www.tax.ny.gov/pdf/2018/inc/it201i_2018.pdf#page=21",
        # 2018 Form IT-196 instructions, New for 2018.
        "https://www.tax.ny.gov/pdf/2018/inc/it196i_2018.pdf#page=1",
        # 2025 Form IT-201 instructions, line 34, whose note gives the choice
        # of a college tuition credit or itemized deduction.
        "https://www.tax.ny.gov/forms/html-instructions/2025/it/it201i-2025.htm#step-5",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ny.tax.income.deductions.itemized
        # Values both choices share, calculated before branching so that
        # both branches inherit them rather than recalculate them. Federal
        # itemizing is not among them: the federal deduction for state and
        # local taxes adds New York City income tax, which follows this
        # election, so the federal choice is not calculated here.
        tax_unit("ny_agi", period)
        standard = tax_unit("ny_standard_deduction", period)
        itemized = tax_unit("ny_itemized_deductions", period)
        tuition = tax_unit("ny_allowable_college_tuition_expenses", period)
        in_nyc = tax_unit.any(tax_unit.members.household("in_nyc", period))
        simulation = tax_unit.simulation
        itemizing_name = None
        not_itemizing_name = None
        itemizing = None
        not_itemizing = None
        try:
            if p.federal_itemization_required:
                # Before 2018, N.Y. Tax Law 615(a) lets only a filer who itemized
                # federally elect the New York itemized deduction. The federal
                # choice is the one made when New York itemizes, as it is taken
                # from the branch where New York itemizes.
                itemizing_name, itemizing = get_ny_itemization_branch(
                    tax_unit, period, itemizes=True
                )
                may_itemize = federal_itemization_eligibility(
                    tax_unit, period, itemizing
                )
                if not may_itemize.any():
                    return may_itemize
            else:
                may_itemize = np.ones(tax_unit.count, dtype=bool)
            in_ny_tu = tax_unit.any(
                tax_unit.members.household("state_code", period) == StateCode.NY
            )
            exceeds_standard = may_itemize & in_ny_tu & (itemized > standard)
            potential_elects = exceeds_standard | (may_itemize & in_ny_tu & in_nyc)
            spouse_heads = coordinated_spouse_heads(tax_unit, period, potential_elects)
            marital_unit = tax_unit.members.marital_unit
            pair_has_not_exceeding = np.zeros(tax_unit.count, dtype=bool)
            if spouse_heads.any():
                # Under N.Y. Tax Law section 615(b)(1), linked separate filers
                # both required to file must make the same election, and may
                # both elect to itemize even when one or both have itemized
                # deductions at or below standard if combined State and City
                # tax is lower.
                pair_has_potential = marital_unit.any(
                    spouse_heads & tax_unit.project(potential_elects)
                )
                in_coordinated_pair = tax_unit.any(spouse_heads)
                not_exceeding = (~in_ny_tu) | (itemized <= standard)
                pair_has_not_exceeding = tax_unit.any(
                    spouse_heads
                    & marital_unit.any(spouse_heads & tax_unit.project(not_exceeding))
                )
                candidates = where(
                    in_coordinated_pair,
                    may_itemize & tax_unit.any(spouse_heads & pair_has_potential),
                    potential_elects,
                )
                candidates = require_matching_spouse_elections(
                    tax_unit, candidates, spouse_heads
                )
            else:
                candidates = potential_elects
            # NYC's refundable school tax credit can move with taxable income
            # even when neither choice exceeds the standard deduction, and
            # linked MFS pairs where either spouse is at or below standard must
            # compare combined tax.
            compare_tax = candidates & ((tuition > 0) | in_nyc | pair_has_not_exceeding)
            if not compare_tax.any():
                return candidates
            if spouse_heads.any():
                comparing_heads = spouse_heads & tax_unit.project(compare_tax)
                compare_tax |= tax_unit.any(
                    spouse_heads & marital_unit.any(comparing_heads)
                )
            if itemizing is None:
                itemizing_name, itemizing = get_ny_itemization_branch(
                    tax_unit, period, itemizes=True
                )
            not_itemizing_name, not_itemizing = get_ny_itemization_branch(
                tax_unit, period, itemizes=False
            )
            # The election moves New York taxable income, which New York City
            # taxable income adds, the Yonkers resident surcharge (a share of
            # each Yonkers resident's net State tax, which can differ across
            # separately living spouses), and active State/City refundable
            # credits listed in the active refundable-credit parameter lists.
            try:
                active_ny_ref = set(
                    parameters(period).gov.states.ny.tax.income.credits.refundable
                )
            except Exception:
                active_ny_ref = None
            try:
                active_nyc_ref = set(
                    parameters(period).gov.local.ny.nyc.tax.income.credits.refundable
                )
            except Exception:
                active_nyc_ref = None

            from policyengine_us.variables.gov.states.ny.tax.income.credits.ny_household_credit_potential import (
                _is_variable_abolished_or_disabled,
            )

            def _is_active_credit(name, active_set):
                if active_set is not None and name not in active_set:
                    return False
                return not _is_variable_abolished_or_disabled(simulation, period, name)

            ny_tax_fixed = _is_variable_abolished_or_disabled(
                simulation, period, "ny_income_tax"
            ) or _has_stored_input(simulation, "ny_income_tax", period)
            ny_ref_fixed = _is_variable_abolished_or_disabled(
                simulation, period, "ny_refundable_credits"
            ) or _has_stored_input(simulation, "ny_refundable_credits", period)
            nyc_tax_fixed = _is_variable_abolished_or_disabled(
                simulation, period, "nyc_income_tax"
            ) or _has_stored_input(simulation, "nyc_income_tax", period)
            nyc_ref_fixed = _is_variable_abolished_or_disabled(
                simulation, period, "nyc_refundable_credits"
            ) or _has_stored_input(simulation, "nyc_refundable_credits", period)
            state_credits = (
                []
                if ny_ref_fixed
                else [
                    c
                    for c in STATE_CREDITS_THE_ELECTION_MOVES
                    if _is_active_credit(c, active_ny_ref)
                ]
            )
            city_credits = (
                []
                if nyc_ref_fixed
                else [
                    c
                    for c in CITY_CREDITS_THE_ELECTION_MOVES
                    if _is_active_credit(c, active_nyc_ref)
                ]
            )
            yonkers_fixed = (
                ny_tax_fixed
                or _is_variable_abolished_or_disabled(
                    simulation, period, "ny_yonkers_income_tax"
                )
                or _has_stored_input(simulation, "ny_yonkers_income_tax", period)
            )
            yonkers_rate = (
                0.0
                if yonkers_fixed
                else parameters(
                    period
                ).gov.local.ny.yonkers.tax.income.resident_surcharge_rate
            )
            # Where the capped household credit (matching ny_eitc.py) is the
            # same under both choices, so is the New York EITC; check the
            # capped credit so supplied ny_household_credit inputs do not hide
            # an EITC shift caused by tax-before-credits dropping below it.
            # Also include active Empire State child credits (ny_ctc and
            # ny_additional_ctc) when a comparing unit has dependents so
            # NYC-tax-driven federal SALT/CTC shifts are reflected.
            if not ny_tax_fixed and not ny_ref_fixed:
                item_hh = min_(
                    itemizing.calculate("ny_income_tax_before_credits", period),
                    itemizing.calculate("ny_household_credit", period),
                )
                std_hh = min_(
                    not_itemizing.calculate("ny_income_tax_before_credits", period),
                    not_itemizing.calculate("ny_household_credit", period),
                )
                household_credit_moves = item_hh != std_hh
                if (compare_tax & household_credit_moves).any():
                    state_credits += [
                        c
                        for c in EITCS_THE_ELECTION_MOVES
                        if _is_active_credit(c, active_ny_ref)
                    ]
                if (compare_tax & (tax_unit("tax_unit_dependents", period) > 0)).any():
                    for ctc_name in (
                        "ny_ctc",
                        "ny_ctc_post_2024",
                        "ny_ctc_pre_2024",
                        "ny_additional_ctc",
                    ):
                        if _is_active_credit(ctc_name, active_ny_ref):
                            state_credits.append(ctc_name)
            tax_if_itemizing = tax_the_election_moves(
                itemizing,
                period,
                state_credits,
                city_credits,
                yonkers_rate,
                ny_tax_fixed=ny_tax_fixed,
                nyc_tax_fixed=nyc_tax_fixed,
            )
            tax_if_not_itemizing = tax_the_election_moves(
                not_itemizing,
                period,
                state_credits,
                city_credits,
                yonkers_rate,
                ny_tax_fixed=ny_tax_fixed,
                nyc_tax_fixed=nyc_tax_fixed,
            )
        finally:
            release_ny_itemization_branch(simulation, itemizing_name, itemizing)
            release_ny_itemization_branch(simulation, not_itemizing_name, not_itemizing)
        # Preserve the larger deduction on a tie only when itemized deductions
        # strictly exceed standard and no tuition credit applies.
        tolerance = 0.01
        savings = tax_if_not_itemizing - tax_if_itemizing
        has_tuition = tuition > 0
        requires_strict_savings = (
            has_tuition | (~exceeds_standard) | pair_has_not_exceeding
        )
        if spouse_heads.any():
            spouse_savings = where(spouse_heads, tax_unit.project(savings), 0)
            pair_savings = marital_unit.sum(spouse_savings)
            savings = where(
                tax_unit.any(spouse_heads),
                tax_unit.sum(where(spouse_heads, pair_savings, 0)),
                savings,
            )
            tuition_heads = spouse_heads & tax_unit.project(has_tuition)
            has_tuition |= tax_unit.any(spouse_heads & marital_unit.any(tuition_heads))
            requires_strict_savings = (
                has_tuition | (~exceeds_standard) | pair_has_not_exceeding
            )
        prefers_itemizing = where(
            requires_strict_savings,
            savings > tolerance,
            savings >= -tolerance,
        )
        return candidates & (~compare_tax | prefers_itemizing)
