from policyengine_us.model_api import *


class hi_tanf_pregnant_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF qualifying pregnancy"
    definition_period = MONTH
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=18",
    )
    defined_for = StateCode.HI

    def formula_2009_07_01(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.eligibility
        return (
            person("is_pregnant", period)
            & person("hi_tanf_pregnancy_verified", period)
            & (person("current_pregnancy_month", period) >= p.pregnancy_month)
        )
