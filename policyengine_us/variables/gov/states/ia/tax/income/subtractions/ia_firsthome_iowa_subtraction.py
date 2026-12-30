from policyengine_us.model_api import *


class ia_firsthome_iowa_subtraction(Variable):
    value_type = float
    entity = Person
    label = "Iowa FirstHome Iowa account subtraction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    # PDF pages 6-7 (12L.3(1)); Schedule 1, line 19, code j
    reference = (
        "https://www.legis.iowa.gov/docs/acts/2026/CH1115.pdf#page=6",
        "https://www.legis.iowa.gov/docs/code/2027/422.7.pdf#page=13",
        "https://revenue.iowa.gov/media/4687/download?inline#page=72",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ia.tax.income.subtractions.firsthome_iowa
        # Iowa Code 12L.3(1) and 422.7(46): each participant deducts the
        # contributions they made, up to the cap per beneficiary. The model
        # pools a participant's contributions across beneficiaries, as the
        # Iowa 529 subtraction does.
        contributions = person("ia_firsthome_iowa_contributions", period)
        beneficiaries = person("ia_firsthome_iowa_beneficiaries", period)
        deductible_contributions = min_(contributions, p.cap * beneficiaries)
        # Iowa Code 422.7(47): interest and earnings, to the extent included.
        earnings = person("ia_firsthome_iowa_earnings", period)
        return deductible_contributions + earnings
