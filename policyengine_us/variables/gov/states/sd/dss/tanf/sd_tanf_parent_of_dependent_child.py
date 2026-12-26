from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.sd.dss.tanf.sd_tanf_dependent_child import (
    FULL_TIME_SECONDARY_AGE_LIMIT,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    has_parent_ids,
    is_parent_of_child_in_spm_unit,
)


class sd_tanf_parent_of_dependent_child(Variable):
    value_type = bool
    entity = Person
    label = "Parent of a South Dakota TANF dependent child in the SPM unit"
    documentation = (
        "Uses parent IDs and reported parenthood when available. "
        "For children with unknown parent IDs in units with no identified parent, "
        "the model presumes parenthood for adults 19 or older within the age-gap bounds "
        "(12 years from the youngest to 50 from the oldest), excluding marked grandparents. "
        "This presumption is not a South Dakota rule. "
        "Supply this flag for each parent when the fallback cannot distinguish "
        "parents from other relatives or household members."
    )
    definition_period = MONTH
    reference = (
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A01.html",
        "https://sdlegislature.gov/api/Rules/67%3A10%3A01%3A04.html",
    )
    defined_for = StateCode.SD

    def formula(person, period, parameters):
        year = period.this_year
        child = person("sd_tanf_dependent_child", period)
        identified_parent = is_parent_of_child_in_spm_unit(person, year, child)
        spouse = medicaid_established_spouse_indices(person, year)
        stepparent = (spouse >= 0) & identified_parent[spouse]
        unknown_child = child & ~has_parent_ids(person, year)

        # The age gap imputes a relationship when relationship inputs are missing.
        age = person("monthly_age", period)
        youngest = person.spm_unit.min(where(unknown_child, age, np.inf))
        oldest = person.spm_unit.max(where(unknown_child, age, -np.inf))
        plausible_parent = (
            (age >= FULL_TIME_SECONDARY_AGE_LIMIT)
            & (age - youngest >= 12)
            & (age - oldest <= 50)
            & ~person("is_grandparent_raising_grandchild", year)
        )
        return (
            identified_parent
            | stepparent
            | (~person.spm_unit.any(identified_parent) & plausible_parent)
        )
