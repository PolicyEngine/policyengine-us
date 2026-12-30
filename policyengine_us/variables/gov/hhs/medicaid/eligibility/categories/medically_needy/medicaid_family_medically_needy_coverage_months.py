from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.medicaid.eligibility.categories.medically_needy._family_coverage import (
    family_coverage,
)


class medicaid_family_medically_needy_coverage_months(Variable):
    entity = Person
    value_type = int
    label = "Months meeting the family Medicaid medically needy test"
    definition_period = YEAR
    documentation = (
        "Count a month if coverage starts during it. Carry pregnancy and "
        "Virginia child protections and accept verified continuation months across years. "
        "Other categories have priority in final eligibility."
    )
    reference = (
        "https://www.law.cornell.edu/cfr/text/42/435.831",
        "https://oepmanuals.dhhs.utah.gov/300_Medicaid_Programs/345_Parents_and_Caretaker_Relatives_Category.htm",
        "https://www.law.cornell.edu/cfr/text/42/435.301",
        "https://www.medicaid.gov/federal-policy-guidance/downloads/sho21007.pdf#page=16",
    )

    def formula(person, period, parameters):
        return family_coverage(person, period, parameters)[0]
