"""Read has_tin when some people were entered with its older name, has_itin."""


def has_taxpayer_number(person, period):
    """Whether each person has a social security number or an ITIN.

    This is has_tin, and also false for someone entered with has_itin false in
    a run where other people were entered with has_tin. Once anyone has a
    has_tin entry, Core fills in its default, true, for everyone else, which
    hides their has_itin entry.

    A person entered both ways with different answers counts as having no
    number, because the two arrays don't show which entry was made for whom. A
    branch with a has_tin entry of its own ignores a has_itin entry on an
    earlier branch.
    """
    has_tin = person("has_tin", period)
    simulation = person.simulation
    entries = getattr(simulation, "_user_input_keys", set())
    for branch_name in simulation._get_visible_branch_names():
        if ("has_tin", branch_name, period) in entries:
            if ("has_itin", branch_name, period) in entries:
                older = simulation.get_holder("has_itin")
                return has_tin & older.get_array(period, branch_name)
            break
    return has_tin
