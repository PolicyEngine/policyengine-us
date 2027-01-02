def _payment_decides(spm_unit, year, names, parameters, checked_by_month=()):
    """Whether the paid amount, and not the modeled status, shows receipt.

    The caller looks at the entries of the variables in `checked_by_month` itself.
    """
    simulation = spm_unit.simulation
    if "tanf" in names:
        # Abolishing TANF ends the payment that tanf counts.
        if parameters(year).gov.hhs.tanf.abolish_tanf:
            return True
    # A reform can also neutralize the payment.
    variables = simulation.tax_benefit_system.variables
    if any(variables[name].is_neutralized for name in (*names, *checked_by_month)):
        return True
    # Core records each input by variable, branch and period. A value that a
    # formula calculated isn't recorded.
    keys = getattr(simulation, "_user_input_keys", None) or ()
    branches = set(simulation._get_visible_branch_names())
    return any(
        name in names and branch in branches and entered.this_year == year
        for name, branch, entered in keys
    )
