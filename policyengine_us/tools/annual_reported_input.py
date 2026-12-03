def calculate_annual_reported_input(simulation, variable_name, period):
    """Use the stored value or default without Core's automatic carry-forward."""
    # Core suppresses carry-forward for variables with a calculate_output hook.
    return simulation.calculate(variable_name, period)
