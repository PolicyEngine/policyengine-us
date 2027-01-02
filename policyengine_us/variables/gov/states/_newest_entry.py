from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def newest_entry(population, name, year):
    """Each row's own newest entry up to this year, as it was entered.

    Once one row enters a year, Core stores the default for every row without
    an entry, which would hide that row's older one. Core also raises older
    amounts with prices. A row without an entry keeps what Core reads.
    """
    simulation = population.simulation
    entered = simulation.get_holder(name).get_input_periods(simulation.branch_name)
    value = population(name, year)
    found = np.zeros(population.count, dtype=bool)
    for entry_year in sorted(entered, reverse=True):
        if entry_year.start <= year.start:
            newest = reported(population, name, entry_year) & ~found
            value = where(newest, population(name, entry_year), value)
            found |= newest
    return value
