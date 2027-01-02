from policyengine_us.model_api import *


class ia_fip_insurer_disability_benefits(Variable):
    value_type = float
    entity = Person
    label = "Iowa FIP disability benefits paid by an insurer"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    reference = (
        "https://www.legis.iowa.gov/docs/iac/chapter/01-07-2026.441.41.pdf#page=20",
        # Employees' Manual 4-E, printed page 12.
        "https://hhs.iowa.gov/media/3970/download",
    )

    def formula(person, period, parameters):
        total = person("disability_benefits", period)
        employer = person("disability_benefits_from_employer_funds", period)
        return max_(0, total - max_(0, employer))
