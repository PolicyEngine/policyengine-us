from policyengine_us.model_api import *


def head_or_spouse_candidates(person, period, *, for_head=False):
    """Members who can be inferred as the tax unit head or spouse.

    People input as tax unit dependents are excluded, so a dependent parent
    or adult child cannot displace the filer or become their spouse. A tax
    unit whose adults are all input as dependents keeps every adult as a
    candidate, as before. Only head selection admits minors, and only
    in units without adults. Declared minor dependents stay excluded.

    ``is_tax_unit_dependent`` is derived from head and spouse status, so this
    reads only its stored value for the period and never runs its formula.
    A stored value that the formula computed can only exist after head and
    spouse were computed for the period, and it flags exactly the people who
    are neither, so excluding them leaves the head and spouse unchanged.
    """
    adult = ~person("is_child", period)
    candidates = adult | ~person.tax_unit.any(adult) if for_head else adult
    input_dependent = person.simulation.get_array("is_tax_unit_dependent", period)
    if input_dependent is None:
        return candidates
    eligible = candidates & ~input_dependent
    return where(person.tax_unit.any(eligible), eligible, adult)
