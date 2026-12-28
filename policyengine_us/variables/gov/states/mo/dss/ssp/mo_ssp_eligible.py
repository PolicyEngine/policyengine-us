from policyengine_us.model_api import *


class mo_ssp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for the Missouri State Supplementary Payment"
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.030",
        "https://dssmanuals.mo.gov/supplemental-aid-to-the-blind/0410-000-00/0410-020-00/",
    )

    def formula(person, period, parameters):
        return person("mo_sab_eligible", period) | person("mo_snc_eligible", period)
