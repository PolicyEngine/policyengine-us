from policyengine_us.model_api import *


class federal_universal_free_school_meals(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = YEAR
    label = "Federal pandemic waivers provide universal free school meals"
    documentation = (
        "Whether federal nationwide COVID-19 waivers let the SPM unit's "
        "schools serve free breakfast and lunch to all students regardless "
        "of household income. The parameter assumes every school used the "
        "waivers; set this input to false for a school that kept charging "
        "for meals."
    )
    reference = (
        "https://www.govinfo.gov/content/pkg/PLAW-116publ127/pdf/PLAW-116publ127.pdf#page=9",
        "https://web.archive.org/web/20220117023349/https://www.fns.usda.gov/cn/covid-19-child-nutrition-response-59",
        "https://web.archive.org/web/20211217185818/https://www.fns.usda.gov/cn/covid-19-child-nutrition-response-85",
    )

    def formula(spm_unit, period, parameters):
        return parameters(period).gov.usda.school_meals.federal_universal_free_meals
