from policyengine_us.model_api import *


class hi_tanf_pregnant_applicant(Variable):
    value_type = bool
    entity = Person
    label = "Hawaii TANF qualifying pregnancy"
    definition_period = MONTH
    # HAR 17-656.1-15(e)
    reference = (
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=18"
    )
    defined_for = StateCode.HI
    documentation = (
        "From July 2009, enter current_pregnancy_month for the verified "
        "claim month. An annual is_pregnant answer alone cannot establish "
        "when the ninth month begins."
    )

    def formula_2009_07_01(person, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.eligibility
        return person("is_pregnant", period) & (
            person("current_pregnancy_month", period) >= p.pregnancy_month
        )

    def formula(person, period, parameters):
        # The rules compiled in June 2009 are the first ones read for the month.
        return person("is_pregnant", period)
