from policyengine_us.model_api import *


class wv_medicaid_ltss_census_bureau_wages(Variable):
    value_type = float
    entity = Person
    label = "West Virginia Medicaid LTSS disregarded Census Bureau wages"
    unit = USD
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Monthly wages paid by the U.S. Census Bureau included within an "
        "applicant's gross earned income and disregarded in West Virginia "
        "SSI-related medically needy institutional LTSS budgeting under "
        "CMS-approved SPA WV-25-0003 (Attachment 2.6-A, Medically Needy "
        "Populations Based on Age, Blindness or Disability, p. 94: "
        "'Wages paid by the Census Bureau are disregarded.'). A monthly "
        "formula resets this input to 0 in unspecified months."
    )
    reference = "https://www.medicaid.gov/medicaid/spa/downloads/WV-25-0003.pdf#page=94"

    def formula(person, period, parameters):
        return 0
