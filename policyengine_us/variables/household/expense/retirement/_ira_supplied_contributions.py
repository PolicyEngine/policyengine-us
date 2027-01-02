from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.tools.own_entries import reported

IRA_CONTRIBUTION_VARIABLES = (
    "traditional_ira_contributions",
    "roth_ira_contributions",
)


def _is_supplied(simulation, name, period):
    """Whether the caller set ``name`` for ``period`` as an input.

    Inputs given when the simulation is built are listed in
    ``simulation.input_variables``. Core records later ``set_input`` calls in
    ``_user_input_keys`` by variable, branch and period. Neither lists a value
    that a formula calculated.
    """
    return name in simulation.input_variables or bool(
        _visible_input_periods(simulation, name, period)
    )


def _visible_input_periods(simulation, name, period):
    keys = getattr(simulation, "_user_input_keys", None) or ()
    branches = set(simulation._get_visible_branch_names())
    return {
        (branch, set_period)
        for variable, branch, set_period in keys
        if variable == name and branch in branches and set_period == period
    }


def supplied_amount(person, name, period):
    """The values the caller set for ``name`` as an input for ``period``, or ``None``.

    This never runs a formula, so it can be read where the formula of ``name``
    is still being calculated. An input for another period doesn't count: the
    amount stored for this one can then come from a formula.
    """
    simulation = person.simulation
    if not has_input_for_period(simulation, name, period):
        return None
    return simulation.get_array(name, period)


def supplied_ira_contributions(person, period):
    """Actual IRA contributions the caller supplied as inputs, by variable.

    Both variables are derived from ``ira_contribution_limit`` through
    ``ira_contribution_scale``, so neither can be calculated while the limit
    or the scale is being calculated. This reads only values the caller set
    as inputs, at construction or later through ``set_input``, and never runs
    a formula, so a value another formula calculated is never mistaken for a
    supplied one. A variable that is not supplied for the period maps to
    ``None``. Core stores an input for every person once any person sets it,
    so a supplied variable replaces its formula for the whole population.
    """
    return {
        name: supplied_amount(person, name, period)
        for name in IRA_CONTRIBUTION_VARIABLES
    }


def traditional_ira_contributions_without_spousal_rule(
    person, period, own_limit, keep_stored_zero=False
):
    """Traditional IRA contributions under a limit that ignores the spousal rule.

    Supplied traditional contributions are returned as given (floored at
    zero). Otherwise desired traditional contributions are scaled, as
    ``ira_contribution_scale`` does, to fit what the limit leaves after any
    supplied Roth contributions, sharing it with desired Roth contributions in
    proportion. This matches ``traditional_ira_contributions`` for anyone the
    IRC 219(c) spousal rule cannot reach, such as a tax unit dependent, without
    reading the tax unit's filing status, with one exception. A person who
    leaves the Roth amount blank keeps the desired one here. Core stores $0 for
    them once somebody else enters theirs, and ``ira_contribution_scale`` reads
    that $0. Keep that zero while Form 2441 line 26 is open.
    """
    supplied = supplied_ira_contributions(person, period)
    supplied_traditional = supplied["traditional_ira_contributions"]
    if supplied_traditional is not None:
        return max_(supplied_traditional, 0)
    desired_traditional = person(
        "traditional_ira_contributions_desired", period
    ) * person("traditional_ira_age_eligible", period)
    supplied_roth = supplied["roth_ira_contributions"]
    desired_roth = person("roth_ira_contributions_desired", period)
    if supplied_roth is None:
        generated_desired = desired_traditional + desired_roth
        available = own_limit
    else:
        # Core records construction inputs too. Only a later set_input
        # supplies every person's amount, including explicit zeros.
        name = "roth_ira_contributions"
        later = getattr(person.simulation.get_holder(name), "_ltss_set_inputs", ())
        if later and _visible_input_periods(
            person.simulation, name, period
        ).intersection(later):
            blank = False
        else:
            own = reported(person, name, period)
            blank = own.any() & ~own & (supplied_roth == 0)
        generated_desired = desired_traditional + desired_roth * (
            blank & ~np.asarray(keep_stored_zero)
        )
        available = max_(own_limit - max_(supplied_roth, 0), 0)
    denominator = where(generated_desired > 0, generated_desired, 1)
    return desired_traditional * min_(available / denominator, 1)
