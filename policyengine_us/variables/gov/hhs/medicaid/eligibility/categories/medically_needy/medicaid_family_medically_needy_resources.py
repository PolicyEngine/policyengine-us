from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._michigan_family import (
    fiscal_total,
)
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_spenddown import (
    family_total,
)


class medicaid_family_medically_needy_resources(Variable):
    entity = Person
    value_type = float
    label = "Family Medicaid resources subject to spenddown asset rules"
    definition_period = MONTH
    unit = USD
    documentation = (
        "Enter the state countable resources after exemptions and attribution. "
        "Liquid holdings of the applicant and responsible relatives proxy these "
        "amounts by default."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.845",
        "https://oepmanuals.dhhs.utah.gov/400_Income_and_Household_Requirments/404-5_Whose_Income_to_Count_for_Family_Related_Medically_Needy_Medicaid.htm",
    )

    def formula(person, period, parameters):
        values = max_(person("ssi_countable_resources", period.this_year), 0)
        total = family_total(person, period, parameters, values, resources=True)
        mi = person.household("state_code_str", period.this_year) == "MI"
        if mi.any():
            total = where(mi, fiscal_total(person, period, parameters, values), total)
        return total
