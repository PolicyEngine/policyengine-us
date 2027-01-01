from policyengine_us.model_api import *


def without_pfic_entries(population, period):
    """Keep state deductions on their existing federal basis.

    Recompute credits and AMT too, since either can absorb the tax.
    """
    simulation = population.simulation
    person = simulation.populations["person"]
    tax = person("pfic_deferred_tax", period)
    interest = person("pfic_deferred_tax_interest", period)
    if not (np.any(tax) or np.any(interest)):
        return population
    branch = get_override_branch(
        simulation,
        "without_pfic_entries",
        period,
        {
            "pfic_deferred_tax": np.zeros_like(tax),
            "pfic_deferred_tax_interest": np.zeros_like(interest),
        },
    )
    return branch.populations[population.entity.key]


class pfic_deferred_tax(Variable):
    value_type = float
    entity = Person
    definition_period = YEAR
    unit = USD
    label = "Deferred tax on PFIC excess distributions"
    documentation = (
        "Enter the increase in tax for prior years from Form 8621, line 16e "
        "(IRC 1291(c)). Enter interest separately in pfic_deferred_tax_interest. "
        "The current-year share is ordinary income under IRC 1291(a)(1)(B). "
        "Include it in miscellaneous_income."
    )
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/1291#c",
        "https://www.irs.gov/pub/irs-pdf/f8621.pdf#page=3",
    )
