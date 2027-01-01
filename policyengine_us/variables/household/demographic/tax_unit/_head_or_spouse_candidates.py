from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR


def head_or_spouse_candidates(person, period):
    """Adults who can be inferred as the tax unit head or spouse.

    People input as tax unit dependents are excluded, so a dependent parent
    or adult child cannot displace the filer or become their spouse. A tax
    unit whose adults are all input as dependents keeps every adult as a
    candidate, as before.
    In modeled years, exclude adults marked unrelated unless they form a
    couple in a marital unit or every candidate is marked unrelated.

    ``is_tax_unit_dependent`` is derived from head and spouse status, so this
    reads only its stored value for the period and never runs its formula.
    A stored value that the formula computed can only exist after head and
    spouse were computed for the period, and it flags exactly the people who
    are neither, so excluding them leaves the head and spouse unchanged.
    """
    adult = ~person("is_child", period)
    input_dependent = person.simulation.get_array("is_tax_unit_dependent", period)
    if input_dependent is None:
        candidates = adult
    else:
        non_dependent_adult = adult & ~input_dependent
        has_non_dependent_adult = person.tax_unit.any(non_dependent_adult)
        candidates = where(has_non_dependent_adult, non_dependent_adult, adult)
    # Earlier years lack the income rules needed for an adult dependent.
    if period.start.year < FIRST_MODELED_YEAR:
        return candidates
    # False is the entry for a dependent who isn't related to the filer.
    related = person("is_related_to_head_or_spouse", period)
    if related.all():
        return candidates
    # Two adults who share a marital unit are a couple, whatever the entry says.
    marital_unit = person.marital_unit
    couple = (marital_unit.nb_persons() == 2) & (marital_unit.sum(candidates) == 2)
    others = person.tax_unit.any(candidates & related)
    return where(others, candidates & (related | couple), candidates)
