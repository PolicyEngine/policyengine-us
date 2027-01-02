from policyengine_core.model_api import *
from policyengine_core.periods import period as to_period
from policyengine_core.projectors import Projector
from policyengine_us.entities import *
from policyengine_us.tools.period_branch import (
    get_branch_for_period,
    get_override_branch,
    released,
    temporary_override_branch,
)
import enum
import sys
import weakref
from fractions import Fraction
import pandas as pd
from policyengine_us.typing import Formula

USD = "currency-USD"


def _program_definition(entity, name):
    return entity.entity.get_variable(name)


def any_month(entity, period, programs):
    """Whether any listed program applies at some time in the period.

    A monthly yes/no flag counts if it is true in any month. A yearly read of
    such a flag gives December alone. The other programs count if together they
    add up to more than zero over the period. A group counts its members. A flag
    with a formula is calculated for every month.
    """
    listed = [_program_definition(entity, name) for name in programs]
    flags = [
        v.name for v in listed if v.definition_period == MONTH and v.value_type is bool
    ]
    others = [name for name in programs if name not in flags]
    applies = add(entity, period, others) > 0
    for month in period.get_subperiods(MONTH):
        applies |= add(entity, month, flags) > 0
    return applies


def round_to_cents(amount):
    """Round a dollar amount to whole cents, as a float64 array.

    Most amounts are stored as float32, which holds most cents only
    approximately. A sum of several of them can land a fraction of a cent
    above or below the whole-cent total they represent: three balances
    entered as 178.57, 1,547.79 and 273.64 add to 2,000.0001 in float32.
    Rounding the sum before an exact-limit comparison compares the total the
    inputs represent, so a split of a total among accounts or people passes
    or fails the limit as the total does.
    """
    return np.round(np.asarray(amount, dtype=np.float64), 2)


def has_whole_cents(amount):
    """Check whether each stored value represents a whole number of cents."""
    amount = np.asarray(amount)
    return amount == round_to_cents(amount).astype(amount.dtype)


def meets_limit_with_share(own, excess, divisor, limit):
    """Compare own resources plus an exact share of parental excess with a limit.

    Own resources, excess and any finite limit use whole cents. The share can
    include fractions of a cent. With float64, 2,048.30 minus 2,000 gives
    48.30000000000018. Adding one third of that to 1,983.90 gives
    2,000.0000000000002. Compare divisor × own + excess with divisor × limit
    in integer cents.

    Positive infinity accepts every share. Negative infinity and NaN reject
    every share.
    """
    own_cents = np.rint(np.asarray(own, dtype=np.float64) * 100).astype(np.int64)
    excess_cents = np.rint(np.asarray(excess, dtype=np.float64) * 100).astype(np.int64)
    limit = np.asarray(limit, dtype=np.float64)
    finite = np.isfinite(limit)
    finite_limits = np.where(finite, limit, 0)
    limit_cents = np.rint(finite_limits * 100).astype(np.int64)
    divisor = np.asarray(divisor).astype(np.int64)
    within_limit = excess_cents <= divisor * (limit_cents - own_cents)
    return np.where(finite, within_limit, np.isposinf(limit))


def decimal_resource_difference(amount, deducted):
    """Subtract decimal amounts exactly for fractional-cent resource reforms."""
    return np.array(
        [
            Fraction(str(left)) - Fraction(str(right))
            for left, right in zip(amount, deducted)
        ],
        dtype=object,
    )


def meets_limit_after_deeming(own, deemed, limit):
    """Compare an unrounded parental share with the remaining resource limit."""
    with np.errstate(invalid="ignore"):
        own, limit = np.broadcast_arrays(own, limit)
        finite = np.isfinite(own) & np.isfinite(limit)
        whole_cent_limit = has_whole_cents(limit)
        difference = limit - own
        remaining = np.where(whole_cent_limit, round_to_cents(difference), difference)
        fractional = finite & ~whole_cent_limit
        if np.any(fractional):
            remaining[fractional] = decimal_resource_difference(
                limit[fractional], own[fractional]
            )
        return np.where(finite, deemed <= remaining, own + deemed <= limit)


def float32_at_most(amount):
    """The largest float32 at or below each amount.

    Float variables are stored as float32, and the nearest float32 can lie
    above the amount: a share of 100.01 is stored as 100.010002, so own
    resources of 1,899.99 plus that share exceed a 2,000 limit that the
    exact total meets. Storing the float32 at or below the amount never
    fails a total that meets the limit. A total over a whole-cent limit
    exceeds it by at least a cent divided by the share's divisor, which is
    more than float32's step for any share below 2**11 dollars and divisor
    below 80, so there the comparison stays exact both ways.
    """
    amount = np.asarray(amount, dtype=np.float64)
    nearest = amount.astype(np.float32)
    below = np.nextafter(nearest, np.float32(-np.inf))
    return np.where(nearest.astype(np.float64) > amount, below, nearest)


def reported_by_month(entity, period, flags):
    """For each month of the period, whether any of these monthly yes/no
    inputs is true.

    A flag that a reform gives a formula, ``adds``, ``subtracts`` or a
    ``defined_for`` is left out: Core reads it for the year in December alone.
    """
    inputs = [
        name
        for name in flags
        if reads_each_month(_program_definition(entity, name), period)
    ]
    return [add(entity, month, inputs) > 0 for month in period.get_subperiods(MONTH)]


def has_input_for_period(simulation, variable, period):
    """Whether the visible array for this exact period was set as an input.

    A nearer branch's stored value shadows its ancestors. Inputs from sibling
    branches or other periods do not apply. Only finite definition periods
    are supported.

    A deleted input stops counting as one, so a value calculated later for
    the same period is not taken for a supplied value.
    """
    period = to_period(period)
    holder = simulation.get_holder(variable)
    if holder.variable.definition_period == ETERNITY:
        raise ValueError("has_input_for_period does not support eternal variables.")
    if holder.variable.is_neutralized:
        return False
    stored_keys = set(holder.get_known_branch_periods())
    input_keys = getattr(simulation, "_user_input_keys", set())
    for branch_name in simulation._get_visible_branch_names():
        if (branch_name, period) in stored_keys:
            return (variable, branch_name, period) in input_keys
    return False


def any_entered(simulation, variables):
    """Whether any of the variables holds an input, for whatever period.

    Calculated values don't count. Unlike has_input_for_period, this also takes
    a variable that a reform stores for all time.
    """
    return any(
        simulation.get_holder(name).get_input_periods(simulation.branch_name)
        for name in variables
    )


def has_input_or_carry_over(simulation, variable, period):
    """Whether Core reads a supplied flag for this period on this branch.

    An exact input wins. For a monthly stock, Core reads the last month of
    the year. An earlier input carries forward only when no formula applies
    to the period Core reads. Calculated values never count as inputs.
    """
    period = to_period(period)
    system = simulation.tax_benefit_system
    definition = system.get_variable(variable)
    if definition.is_neutralized:
        return False
    inputs = simulation.get_holder(variable).get_input_periods(simulation.branch_name)
    if (
        definition.definition_period == MONTH
        and period.unit == YEAR
        and definition.quantity_type == STOCK
        and period not in inputs
    ):
        period = period.get_subperiods(MONTH)[-1]
    return period in inputs or (
        system.auto_carry_over_input_variables
        and definition.calculate_output is None
        and definition.get_formula(period) is None
        and not definition.adds
        and not definition.subtracts
        and any(source.start <= period.start for source in inputs)
    )


# The classes of the variables that a CountryTaxBenefitSystem loads from the
# model's variables directory. Core loads each variable file as a module of
# its own for each system, so each system adds its own classes here. A reload
# of this module keeps the classes recorded before it.
MODEL_VARIABLE_CLASSES = globals().setdefault(
    "MODEL_VARIABLE_CLASSES", weakref.WeakSet()
)

# The model's package, whose variables modules declare the same classes.
MODEL_VARIABLES_PACKAGE = "policyengine_us.variables."

# Attributes that describe a variable without changing what Core calculates
# for it, and those the check compares apart. It compares every other
# attribute, so one it does not list here counts as a change.
DESCRIPTIVE_ATTRIBUTES = frozenset(
    {
        "name",
        "label",
        "documentation",
        "reference",
        "unit",
        "cerfa_field",
        "metadata",
        "category",
        "module_name",
        "index_in_module",
        "hidden_input",
        "_explicit_attribute_names",
        # The check compares these apart, below.
        "baseline_variable",
        "is_neutralized",
        "formulas",
        "end",
    }
)


def record_model_variable_classes(system):
    """Record the classes of the variables a system loaded from the model's
    variables directory. Call it before any reform changes the variables."""
    MODEL_VARIABLE_CLASSES.update(
        type(variable) for variable in system.variables.values()
    )


def _model_class(cls):
    """Whether a class is the model's own declaration of a variable: one
    that Core loaded from the model's variables directory, or the class the
    package's own module declares."""
    if cls in MODEL_VARIABLE_CLASSES:
        return True
    module_name = getattr(cls, "__module__", None)
    return (
        isinstance(module_name, str)
        and module_name.startswith(MODEL_VARIABLES_PACKAGE)
        and getattr(sys.modules.get(module_name), cls.__name__, None) is cls
    )


def _model_formula_owner(formula):
    """The model declaration that declares a formula, or None."""
    owner_name = getattr(formula, "__qualname__", "").partition(".")[0]
    owner = getattr(
        sys.modules.get(getattr(formula, "__module__", None)), owner_name, None
    )
    if not (isinstance(owner, type) and _model_class(owner)):
        return None
    # A copy of the declaration's function keeps its code and names but can
    # read other globals.
    return owner if vars(owner).get(formula.__name__) is formula else None


def _same_formula(first, second):
    if first is second:
        return True
    if first is None or second is None:
        return False
    # Core's copy of a variable file and the package's import of it declare
    # the same formula as two functions with equal code.
    first_owner = _model_formula_owner(first)
    second_owner = _model_formula_owner(second)
    return (
        first_owner is not None
        and second_owner is not None
        and first_owner.__name__ == second_owner.__name__
        and first.__name__ == second.__name__
        and first.__code__ == second.__code__
        and first.__defaults__ == second.__defaults__
        and first.__closure__ is None
        and second.__closure__ is None
    )


def reads_each_month(variable, period):
    """Whether reading a variable in each month of a year requests nothing
    beyond Core's read of it for the year.

    A variable defined by year has no months to read. Core reads a flow
    defined by month for a year as the sum of its months, so reading each
    month requests the months Core reads. It reads a stock for a year as its
    last month, so reading each month requests nothing more only where the
    stock calculates nothing in any month of the year: it has no formula in
    effect in any of them, no ``adds`` or ``subtracts`` and no
    ``defined_for``, so each month holds an input, an earlier input that Core
    carries forward, or the default.
    """
    if variable.definition_period != MONTH:
        return False
    if variable.quantity_type != STOCK:
        return True
    if not (
        variable.defined_for is None
        and variable.adds is None
        and variable.subtracts is None
    ):
        return False
    months = to_period(period).get_subperiods(MONTH)
    return all(variable.get_formula(month) is None for month in months)


def _ended(variable, period):
    """Whether the variable's end date falls before the period, as Core
    tests it."""
    return variable.end is not None and to_period(period).start.date > variable.end


def _same_attribute(first, second):
    if first is second:
        return True
    # Core loads each variable file as a module of its own, so an enum that a
    # reform imports is a copy of the model's. Compare enums by their names.
    if all(
        isinstance(value, type) and issubclass(value, enum.Enum)
        for value in (first, second)
    ):
        return first.__name__ == second.__name__ and [
            (member.name, member.value) for member in first
        ] == [(member.name, member.value) for member in second]
    if all(isinstance(value, enum.Enum) for value in (first, second)):
        return (
            type(first).__name__ == type(second).__name__ and first.name == second.name
        )
    key = getattr(first, "key", None)
    if key is not None and key == getattr(second, "key", None):
        return True
    try:
        return bool(first == second)
    except (TypeError, ValueError):
        return False


def reform_changed_variable(system, variable, period):
    """Whether a reform changed how the model calculates the variable in the
    period.

    Core marks a neutralized variable, and an abolition parameter that is
    true for the period zeroes the variable. Otherwise the check follows the
    variable's ``baseline_variable`` links back to the first class loaded
    for it. That class must be the model's own declaration: one a
    CountryTaxBenefitSystem loaded from the model's variables directory, or
    the class the package's own module declares. A class that
    ``replace_variable`` loads from anywhere else counts as changed in every
    period, whatever module it declares. The variable then counts as changed
    in a period whose formula differs from the declaration's, whose end date
    falls before the period where the declaration's does not, or the
    reverse, or in any period when an attribute other than its descriptive
    ones differs. The check compares with a variable built afresh from the
    declaration, so an update, or a change made to a loaded variable or a
    copy of one, counts.

    The check covers changes a reform makes through Core: replacing,
    updating or neutralizing a variable, or changing parameters. It cannot
    see a change to the declaration itself, such as a class attribute or a
    global of the model's module that code patches after import.
    """
    variable = system.get_variable(variable)
    if variable.is_neutralized:
        return True
    try:
        if bool(system.parameters(period).gov.abolitions[variable.name]):
            return True
    except Exception:
        pass
    model = variable
    while model.baseline_variable is not None:
        model = model.baseline_variable
    if not _model_class(type(model)):
        return True
    declared = type(model)()
    # The system points some inputs' uprating at per-capita series after
    # loading them, on a copy it registers in place of the loaded variable,
    # so uprating compares with the loaded variable.
    for name in ("uprating", "_uprating"):
        if name in vars(model):
            vars(declared)[name] = vars(model)[name]
    if not _same_formula(variable.get_formula(period), declared.get_formula(period)):
        return True
    if _ended(variable, period) != _ended(declared, period):
        return True
    names = (set(vars(variable)) | set(vars(declared))) - DESCRIPTIVE_ATTRIBUTES
    return not all(
        _same_attribute(getattr(variable, name, None), getattr(declared, name, None))
        for name in names
    )


def earliest_input_year(simulation):
    """The earliest year for which the simulation holds a supplied input.

    Supplied inputs are the values ``set_input`` stored, from a dataset, a
    situation, or a branch this simulation reads, and still stores. Core
    records them apart from the values formulas calculate, so the answer does
    not depend on what has been calculated. Inputs for an eternal variable
    have no year and are skipped. Returns None when there are none.

    Before this year every input reads as its default: a variable is carried
    over or uprated only from a period it is known in, never back from a
    later one.

    Inputs of a variable the tax-benefit system no longer has, or has
    neutralized, are skipped: they are never read. Social Security calculator
    records and output overrides are also skipped: a historical earnings-test
    amount, COLA decision or calculator result is not a tax-year income return
    for the IRMAA lookback. The four component controls
    ``social_security_retirement_cola_override``,
    ``social_security_disability_cola_override``,
    ``social_security_survivors_cola_override`` and
    ``social_security_dependents_cola_override`` are excluded by exact name
    for the same reason. The Kansas answer
    ``ks_fstc_disability_lasted_all_year`` is excluded too, because it says
    nothing about a year's income. Legacy ``social_security_*_cola_withheld`` inputs
    still count, preserving their existing income-history behavior. Formulas
    that read this cache their result, so inputs set after they have run do
    not change it.
    """
    return min(
        (period.start.year for _, _, period in _visible_inputs(simulation)),
        default=None,
    )


def _visible_inputs(simulation):
    """Stored input keys that count toward the start of the input history."""
    visible_branches = set(simulation._get_visible_branch_names())
    variables = simulation.tax_benefit_system.variables
    periods_by_variable = {}
    for variable, branch_name, period in getattr(simulation, "_user_input_keys", ()):
        if (
            branch_name in visible_branches
            and period.unit != ETERNITY
            and not variable.startswith(("ss_calculator_", "ss_calculated_"))
            and variable
            not in (
                "social_security_retirement_cola_override",
                "social_security_disability_cola_override",
                "social_security_survivors_cola_override",
                "social_security_dependents_cola_override",
                "ks_fstc_disability_lasted_all_year",
            )
            and variable in variables
            and not variables[variable].is_neutralized
        ):
            periods_by_variable.setdefault(variable, set()).add((branch_name, period))
    for variable, input_keys in periods_by_variable.items():
        stored = simulation.get_holder(variable).get_known_branch_periods()
        for branch_name, period in input_keys.intersection(stored):
            yield variable, branch_name, period


def earliest_input_year_by_household(simulation):
    """For each person, the earliest year their household holds an input for.

    earliest_input_year asks this of everybody at once, so an unrelated
    household's input moves its answer. The same inputs count here. Infinity
    stands for a household without any.

    The stored arrays can't tell whose input a value is: once one person
    supplies a variable, Core fills the year with defaults for everybody else.
    The situation's own records can. A group's input counts for the household
    of each member. An array set after the simulation was built holds a value
    for everybody, zeros included, so it counts for every household. Without
    records, as in a dataset, or with a single household, this is
    earliest_input_year.
    """
    return _earliest_input_year_by_group(
        simulation, simulation.populations["household"]
    )


def earliest_input_year_by_tax_unit(simulation):
    """For each person, count only inputs reaching their own return."""
    return _earliest_input_year_by_group(simulation, simulation.populations["tax_unit"])


def _earliest_input_year_by_group(simulation, groups):
    from policyengine_us.tools.marital_units import _dated_values
    from policyengine_us.variables.gov.simulation.behavioral_response_measurements import (
        PRE_RESPONSE_INPUTS,
    )
    from policyengine_us.variables.input.employer_payroll import (
        _PAYROLL_OVERRIDE_NAMES,
    )

    situation = (
        getattr(simulation, "situation_input", None)
        or getattr(simulation, "_ltss_builder_input", None)
        or {}
    )
    people = len(situation.get("people") or {})
    # Axes repeat the people and groups of the records in the same order.
    cells = simulation.persons.count // people if people else 1
    if not people or groups.count == cells:
        first = earliest_input_year(simulation)
        return np.full(simulation.persons.count, np.inf if first is None else first)

    # The model stores inputs of these variables under another name. It renames
    # them before it builds the arrays, so they don't look like one set later.
    renamed = {
        **PRE_RESPONSE_INPUTS,
        **_PAYROLL_OVERRIDE_NAMES,
        "state_code_str": "state_code",
    }
    stored = set()
    set_later = []
    for name, branch, period in _visible_inputs(simulation):
        if period.start is None:
            continue
        stored.add((name, period.start.year))
        later = getattr(simulation.get_holder(name), "_ltss_set_inputs", ())
        if (branch, period) in later:
            set_later.append((name, period.start.year))

    default = (
        getattr(simulation, "_ltss_builder_default_period", None)
        or simulation.default_input_period
    )
    inputs = [
        (row, name, values)
        for population in simulation.populations.values()
        for row, record in enumerate(
            (situation.get(population.entity.plural) or {}).values()
        )
        for name, values in record.items()
    ]
    inputs += [
        (
            axis.get("index") or 0,
            axis["name"],
            {axis["period"]: True} if axis.get("period") else True,
        )
        for group in situation.get("axes") or ()
        for axis in group
    ]
    if default is None:
        # The builder used one default for undated entries. Recover it only
        # when one stored year remains after accounting for explicit dates
        # and arrays supplied later. Include both names of renamed inputs.
        unmatched = stored.difference(set_later)
        undated = set()
        for _, name, values in inputs:
            for start, _ in _dated_values({name: values}, name, None):
                for key in (name, renamed.get(name, name)):
                    if start is None:
                        undated.add(key)
                    else:
                        unmatched.discard((key, start.year))
        candidates = {year for key, year in unmatched if key in undated}
        if len(candidates) == 1:
            default = candidates.pop()

    group_of = groups.members_entity_id[:people]
    first = np.full(groups.count // cells, np.inf)
    for row, name, values in inputs:
        for start, _ in _dated_values({name: values}, name, default):
            # Without a default period, an undated entry applies in every
            # year stored under the original or renamed input.
            years = (
                [start.year]
                if start is not None
                else sorted(
                    {
                        year
                        for stored_name, year in stored
                        if stored_name in (name, renamed.get(name, name))
                    }
                )
            )
            for input_year in years:
                own = {(name, input_year), (renamed.get(name, name), input_year)}
                for stored_name, year in own & stored:
                    population = simulation.get_holder(stored_name).population
                    members = (
                        row
                        if population.entity.is_person
                        else population.members_entity_id[:people] == row
                    )
                    affected = group_of[members]
                    first[affected] = np.minimum(first[affected], year)

    first = np.minimum(first, min((year for _, year in set_later), default=np.inf))
    return np.tile(first, cells)[groups.members_entity_id]


def on_federal_return(person, period):
    """Count related nondependents even when spouse roles are incomplete."""
    return ~person("is_tax_unit_dependent", period) & (
        person("is_related_to_head_or_spouse", period)
        | person("is_tax_unit_head_or_spouse", period)
    )


def unrelated_nonfiler(person, period):
    """An unrelated member who is neither a filer nor a dependent."""
    return ~on_federal_return(person, period) & ~person("is_tax_unit_dependent", period)


def tax_unit_non_dep_sum(var, tax_unit, period):
    return tax_unit.sum(
        tax_unit.members(var, period) * on_federal_return(tax_unit.members, period)
    )


def above_the_line(parameters, period, deductions):
    """
    Those of `deductions` that federal adjusted gross income now subtracts.

    A reform repeals an above-the-line deduction by taking it off
    gov.irs.ald.deductions. The deduction's own formula is then zero, so every
    formula that reads it follows. Some amounts are inputs with no formula, so
    a formula that adds one back to adjusted gross income reads only what is
    still on the list: an amount nobody deducted is already in that income.
    """
    current = parameters(period).gov.irs.ald.deductions
    return [deduction for deduction in deductions if deduction in current]


# The above-the-line deductions that are inputs, with no formula of their own.
ABOVE_THE_LINE_INPUTS = (
    "domestic_production_ald",
    "early_withdrawal_penalty",
    "health_savings_account_ald",
    "puerto_rico_income",
    "qualified_adoption_assistance_expense",
    "specified_possession_income",
    "us_bonds_for_higher_ed",
)

# The parts of loss_ald, the deduction for business and capital losses. They
# still measure the losses after a reform repeals the deduction.
LOSS_ALD_PARTS = (
    "limited_business_loss",
    "capital_losses_allowed_against_gains",
    "limited_capital_loss",
)


def without_repealed_deductions(parameters, period, amounts):
    """
    `amounts` without any above-the-line deduction that a reform has repealed.

    For a list of amounts added back to federal adjusted gross income. The
    income behind a repealed deduction is already in it. The parts of loss_ald
    go when loss_ald is off the list.
    """
    current = parameters(period).gov.irs.ald.deductions
    repealed = [name for name in ABOVE_THE_LINE_INPUTS if name not in current]
    if "loss_ald" not in current:
        repealed.extend(LOSS_ALD_PARTS)
    return [amount for amount in amounts if amount not in repealed]


def tax_unit_non_dep_add(tax_unit, period, variables, include_dependents=()):
    """
    Add variables over a tax unit's head and spouse, leaving out dependents.

    Like `add`, but a person-level variable is summed only over members who
    are not tax unit dependents, whose items belong on their own returns
    (irs_gross_income leaves them out of the filer's federal AGI the same
    way). Person-level variables named in `include_dependents` are summed
    over every member: they are the filer's amounts even when recorded on a
    dependent. A variable of any other entity falls back to `add`, so a
    tax-unit-level variable is added as is and must already describe the
    filer's own return. Variables are added in the order given.
    """
    if tax_unit.entity.key != "tax_unit":
        raise ValueError(
            f"tax_unit_non_dep_add needs a tax unit, not a {tax_unit.entity.key}."
        )
    # float32 like the model's values, so the sum rounds as `add`'s does.
    total = np.zeros(tax_unit.count, dtype=np.float32)
    # A person.tax_unit projector reports the underlying tax-unit count,
    # but its calculations and sums return one value per person.
    if isinstance(tax_unit, Projector):
        total = tax_unit.transform_and_bubble_up(total)
    for variable in variables:
        variable_entity = tax_unit.entity.get_variable(
            variable, check_existence=True
        ).entity
        if not variable_entity.is_person:
            total = total + add(tax_unit, period, [variable])
        elif variable in include_dependents:
            total = total + tax_unit.sum(tax_unit.members(variable, period))
        else:
            total = total + tax_unit_non_dep_sum(variable, tax_unit, period)
    return total


def person_share_of_tax_unit_amount(
    person,
    period,
    tax_unit_variable,
    person_variable,
    split_between_spouses=False,
):
    """
    Attribute a tax unit's amount to its members.

    Dependents keep their own person-level amounts, which a tax-unit amount
    describing the filer's return leaves out. The head and spouse get their
    own amounts when those sum to the tax unit's amount. When the tax-unit
    amount differs, as when it is an input or a reform changes its formula,
    the head's and spouse's own amounts are scaled to sum to it; if they have
    no own amounts, the head takes it, or with `split_between_spouses` the
    head and spouse take equal halves, which does not depend on which spouse
    is labelled head. With non-negative own amounts and a non-negative
    tax-unit amount, as for deductions, no share is negative. Every tax unit
    is assumed to have a head.
    """
    # The person-level projector returns tax-unit values for each member.
    tax_unit = person.tax_unit
    own = person(person_variable, period)
    filer = on_federal_return(person, period)
    filers_own = tax_unit.sum(own * filer)
    amount = tax_unit(tax_unit_variable, period)
    # The tax-unit amount is stored in float32, so compare in its precision.
    matches = amount == filers_own.astype(amount.dtype)
    has_own = filers_own > 0
    scale = np.divide(
        amount,
        filers_own,
        out=np.zeros_like(filers_own, dtype=float),
        where=has_own,
    )
    is_head = person("is_tax_unit_head", period)
    if split_between_spouses:
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        takes_unattributed = head_or_spouse / max_(tax_unit.sum(head_or_spouse), 1)
    else:
        takes_unattributed = is_head
    reconciled = own * scale + takes_unattributed * where(has_own, 0, amount)
    filer_share = where(matches, own, reconciled)
    return where(filer, filer_share, own)


def person_non_dep_add(person, period, variables, include_dependents=()):
    """
    Add person-level variables for each person, leaving out dependents' own.

    Like `add` over people, for per-person amounts that are later pooled into
    the filer's return. A tax unit dependent's own items belong on their own
    return, as irs_gross_income leaves their income off this one, so a
    dependent gets zero for every variable except those named in
    `include_dependents`: the filer's amounts even when recorded on a
    dependent, such as medical expenses the filer paid for them. Variables
    must be person-level; `add` rejects others.
    """
    if not person.entity.is_person:
        raise ValueError(
            f"person_non_dep_add needs a person, not a {person.entity.key}."
        )
    filer = on_federal_return(person, period)
    total = np.zeros(person.count, dtype=np.float32)
    for variable in variables:
        amount = add(person, period, [variable])
        if variable in include_dependents:
            total = total + amount
        else:
            total = total + filer * amount
    return total


def filer_share(person, period, amounts):
    """
    Each head's or spouse's share of the tax unit's total of `amounts`.

    `amounts` is a person-level array. A tax unit dependent's share is zero,
    as their items belong on their own returns. When the head's and spouse's
    amounts add up to zero or less, they share equally.
    """
    tax_unit = person.tax_unit
    filer = on_federal_return(person, period)
    filer_amounts = filer * amounts
    total = tax_unit.sum(filer_amounts)
    filers = tax_unit.sum(filer)
    equal = np.divide(
        filer.astype(float),
        filers,
        out=np.zeros_like(filers, dtype=float),
        where=filers > 0,
    )
    proportional = np.divide(
        filer_amounts,
        total,
        out=np.zeros_like(total, dtype=float),
        where=total > 0,
    )
    return where(total > 0, proportional, equal)


def get_itemization_branch(tax_unit, period, itemizes: bool):
    """
    The branch of ``tax_unit``'s simulation that fixes ``tax_unit_itemizes``.

    It is named ``itemizing`` or ``not_itemizing``. When some tax unit repays
    more than $3,000 of claim of right income (26 U.S.C. 1341), the branch
    also takes this simulation's method, ``claim_of_right_credit_applies``, as
    an input, so it never chooses one for itself: with itemizing fixed, a
    branch would choose the method best for that choice, not the method this
    simulation uses. Every caller asks for the same inputs, so they share one
    branch. With no qualifying repayment the method is false everywhere and is
    left out, which keeps the branch sharing this simulation's cache.
    """
    overrides = {"tax_unit_itemizes": np.full(tax_unit.count, itemizes, dtype=bool)}
    if tax_unit("claim_of_right_section_1341_eligible", period).any():
        overrides["claim_of_right_credit_applies"] = tax_unit(
            "claim_of_right_credit_applies", period
        )
    return get_override_branch(
        tax_unit.simulation,
        "itemizing" if itemizes else "not_itemizing",
        period,
        overrides,
    )


def sum_contained_tax_units(var, population, period):
    tax_unit = population.members.tax_unit.reference_entity
    values = tax_unit(var, period)
    is_head = population.members("is_tax_unit_head", period)
    person_level_values = tax_unit.project(values) * is_head
    return population.sum(person_level_values)


infinity = np.inf


def sum_among_non_dependents(variable: str) -> Callable:
    def formula(tax_unit, period, parameters):
        return tax_unit_non_dep_sum(variable, tax_unit, period)

    return formula


def spouse(person: Population, period: int, variable: str) -> ArrayLike:
    values = person(variable, period)
    return (person.marital_unit.sum(values) - values).astype(values.dtype)


def in_state(state):
    def is_eligible(population, period, parameters):
        return population("state_code_str", period) == state

    return is_eligible


def get_previous_threshold(values: ArrayLike, thresholds: ArrayLike) -> ArrayLike:
    """
    Return the previous threshold in the sequence of thresholds.
    """
    t = np.array(thresholds)
    return t[max_((t <= values.reshape((1, len(values))).T).sum(axis=1) - 1, 0)]
