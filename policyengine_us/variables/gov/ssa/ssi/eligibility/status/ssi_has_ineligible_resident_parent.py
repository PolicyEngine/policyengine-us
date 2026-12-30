from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    co_resident_parent_indices,
    has_parent_ids,
)


class ssi_has_ineligible_resident_parent(Variable):
    value_type = bool
    entity = Person
    label = "Has an SSI-ineligible resident parent"
    definition_period = YEAR
    reference = (
        "https://www.ecfr.gov/current/title-20/section-416.1160#p-416.1160(d)",
        "https://www.ecfr.gov/current/title-20/section-416.1165",
    )

    def formula(person, period, parameters):
        ineligible = person("is_ssi_ineligible_parent", period)
        # A child count cannot say which child belongs to the parent.
        fallback = person.tax_unit.any(ineligible)
        linked = has_parent_ids(person, period)
        if not np.any(linked):
            return fallback

        spouse = _ssi_spouse_index(person, period)
        qualifying = ineligible | ((spouse >= 0) & ineligible[np.maximum(spouse, 0)])
        first, second = co_resident_parent_indices(person, period)
        resident = ((first >= 0) & qualifying[np.maximum(first, 0)]) | (
            (second >= 0) & qualifying[np.maximum(second, 0)]
        )

        # 0 means unknown, so a single ID leaves the other parent open. Then an
        # ineligible parent anywhere on the return still counts, as before.
        one = person("parent_1_id", period)
        two = person("parent_2_id", period)
        both_named = (one != 0) & (two != 0) & (one != two)
        return resident | (fallback & ~both_named)
