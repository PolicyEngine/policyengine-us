from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._non_filer_household import (
    claimed_spouse_index,
)
from policyengine_us.variables.household.demographic.person._parent_links import (
    household_has_parent_ids,
)
from policyengine_us.variables.gov.hhs.medicaid.income.medicaid_in_parent_household import (
    household_spouse_indices,
)


class medicaid_family_medically_needy_budget_size(Variable):
    entity = Person
    value_type = int
    label = "Family members in the applicant\u2019s medically needy budget"
    definition_period = MONTH
    documentation = (
        "Report the state unit size including expected children. The existing "
        "Medicaid household size is the default when the state unit is "
        "unspecified."
    )
    reference = "https://www.law.cornell.edu/cfr/text/42/435.831"

    def formula(person, period, parameters):
        year = period.this_year
        size = person("medicaid_household_size", year)
        pa = person.household("state_code_str", year) == "PA"
        if pa.any():
            # The MAGI default can omit a separately filing spouse when
            # there are no parent links and no cohabiting-spouse flag.
            # Count that spouse once until the month after separation.
            spouse = household_spouse_indices(person, year)
            unit = person.tax_unit.reference_entity.members_entity_id
            counted = (
                (unit == unit[spouse])
                | (claimed_spouse_index(person, year) >= 0)
                | person.tax_unit("cohabitating_spouses", year)
                | household_has_parent_ids(person, year)
            )
            apart = person("pa_ssp_spouse_is_individual", period)
            married = pa & (spouse >= 0)
            size = size + (married & ~counted & ~apart) - (married & counted & apart)
        return max_(size, 1)
