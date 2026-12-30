from policyengine_us.model_api import *


class ssi_countable_resources(Variable):
    value_type = float
    entity = Person
    label = "SSI countable resources"
    documentation = (
        "Countable resources for SSI eligibility. Includes liquid assets "
        "(bank accounts, stocks, bonds) but excludes home, one vehicle, "
        "household goods, and retirement accounts per SSI rules."
    )
    unit = USD
    definition_period = YEAR
    quantity_type = STOCK
    reference = (
        "https://secure.ssa.gov/poms.nsf/lnx/0501140000",  # POMS SI 01140.000 - Types of Countable Resources
    )

    dtype = np.float64

    def formula(person, period, parameters):
        sources = parameters(period).gov.ssa.ssi.eligibility.resources.countable
        # Recover each balance's cents before adding across asset types.
        cents = np.zeros(person.count, dtype=np.float64)
        for source in sources:
            cents += np.rint(person(source, period).astype(np.float64) * 100)
        return cents / 100
