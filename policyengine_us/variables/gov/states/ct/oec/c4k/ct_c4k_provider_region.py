from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ct.oec.c4k.ct_c4k_region import (
    CTC4KRegion,
)


class ct_c4k_provider_region(Variable):
    value_type = Enum
    entity = Person
    possible_values = CTC4KRegion
    default_value = CTC4KRegion.NORTH_CENTRAL
    definition_period = MONTH
    defined_for = StateCode.CT
    label = "Connecticut Care 4 Kids provider payment region"
    documentation = (
        "Uses the provider town when recognized; otherwise uses "
        "the existing household-level region approximation."
    )
    reference = (
        "https://eregulations.ct.gov/eRegsPortal/Browse/RCSA/Title_17bSubtitle_17b-749_HTML/",
        "https://www.ctcare4kids.com/wp-content/uploads/2025/12/Care-4-Kids-Weekly-Payment-Rates-1.1.26.pdf#page=3",
    )

    def formula(person, period, parameters):
        # Sec. 17b-749-13(c)(7): the location of each child's care
        # determines the region, not the family's county.
        town = np.char.upper(
            np.char.strip(person("ct_c4k_provider_town", period).astype(str))
        )
        p = parameters(period).gov.states.ct.oec.c4k.region.towns
        fallback = person.household("ct_c4k_region", period)
        return select(
            [
                np.isin(town, p.eastern),
                np.isin(town, p.north_central),
                np.isin(town, p.northwest),
                np.isin(town, p.south_central),
                np.isin(town, p.southwest),
            ],
            [
                CTC4KRegion.EASTERN,
                CTC4KRegion.NORTH_CENTRAL,
                CTC4KRegion.NORTHWEST,
                CTC4KRegion.SOUTH_CENTRAL,
                CTC4KRegion.SOUTHWEST,
            ],
            default=fallback,
        )
