def tanf_status_reports(spm_unit, variable, period):
    """Read TANF observations available by this month, newest first."""
    simulation = spm_unit.simulation
    holder = simulation.get_holder(variable)
    branch = simulation.branch_name
    reports = (
        known
        for known in holder.get_input_periods(branch)
        if known.start <= period.start
    )
    for known in sorted(
        reports,
        key=lambda known: (known.start, known.unit == period.unit, -known.size),
        reverse=True,
    ):
        yield known, holder.get_array(known, branch)
