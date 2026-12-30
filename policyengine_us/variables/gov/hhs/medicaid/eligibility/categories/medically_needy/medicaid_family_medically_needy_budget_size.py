from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.income._household_sum import (
    medicaid_household_sum,
)
from policyengine_us.variables.gov.hhs.medicaid.income._medicaid_parents import (
    medicaid_established_spouse_indices,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._iowa_family import (
    iowa_family_total,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._michigan_family import (
    fiscal_total,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy.va_medicaid_medically_needy_youth_status import (
    va_youth_budget,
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
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://oepmanuals.dhhs.utah.gov/400_Income_and_Household_Requirments/404-1_Parents_and_Caretaker_Relatives_Medically_Needy_Household_Composition.htm",
    )

    def formula(person, period, parameters):
        size = max_(person("medicaid_household_size", period.this_year), 1)
        state = person.household("state_code_str", period.this_year)
        mi = state == "MI"
        ia = state == "IA"
        if (mi | ia).any():
            # BEM 211 p. 5 and 441 IAC 75.8(2)(a) count unborn children.
            expected = where(
                person("is_pregnant", period.this_year),
                max_(person("current_pregnancies", period.this_year), 1),
                0,
            )
            if mi.any():
                size = where(
                    mi, fiscal_total(person, period, parameters, 1 + expected), size
                )
            if ia.any():
                size = iowa_family_total(person, period, parameters, 1 + expected, size)
        ut = state == "UT"
        if ut.any():
            # Utah 404-1(1)-(2). Exclude SSI recipients from the default
            # unit without changing the dependent-child relationship.
            ssi = ut & person("receives_ssi", period)
            if ssi.any():
                year = period.this_year
                spouse = medicaid_established_spouse_indices(person, year)
                spouse_ssi = where(spouse >= 0, ssi[spouse], False)
                separate = person.tax_unit("cohabitating_spouses", year) & (
                    person.tax_unit("head_spouse_count", year) == 1
                )
                excluded = medicaid_household_sum(
                    person,
                    year,
                    ssi,
                    spouse_ssi,
                    person.tax_unit.sum(separate & spouse_ssi),
                )
                size = where(ut, max_(size - excluded, 1), size)
        va = state == "VA"
        if va.any():
            _, separate = va_youth_budget(person, period, parameters)
            size = where(va & separate, 1, size)
        return size
