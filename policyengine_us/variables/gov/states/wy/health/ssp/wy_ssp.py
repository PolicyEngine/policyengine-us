from policyengine_us.model_api import *


class wy_ssp(Variable):
    value_type = float
    entity = Person
    label = "Wyoming State Supplemental Payment"
    definition_period = MONTH
    unit = USD
    defined_for = "wy_ssp_eligible"
    reference = (
        # PDF pages 19-20
        "https://wyoleg.gov/2016/Chapter/SF0001.PDF#page=19",
        # PDF pages 18-19
        "https://wyoleg.gov/2018/Enroll/HB0001.pdf#page=18",
        "https://wyoleg.gov/2020/Enroll/SF0001.pdf#page=23",
        "https://wyoleg.gov/2021/Enroll/HB0001.pdf#page=27",
        "https://ecom.wyo.gov/m1800-other-programs/m1804-state-supplemental-payments",
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=7",
    )

    def formula_2015(person, period, parameters):
        # The model has no rate before 2015 and pays nothing then.
        p = parameters(period).gov.states.wy.health.ssp
        rates = p.amount_by_living_arrangement
        own = rates.OWN_HOUSEHOLD
        hosted = rates.ANOTHER_PERSONS_HOUSEHOLD
        arrangement = person("ssi_federal_living_arrangement", period)
        categories = arrangement.possible_values
        couple = person("ssi_couple_computation_applies", period)
        # From July 2016 the act pays this rate to each member of a couple.
        # M1804 defines a couple as an eligible individual with an eligible spouse.
        if period.start >= (2016, 7, 1):
            spouse = person("ssi_co_resident_spouse_index", period.this_year)
            eligible = (
                person("is_ssi_eligible", period)
                | (person("ssi", period) > 0)
                | person("receives_ssi", period)
            )
            # Preserve the estimate for an unknown spouse.
            couple = couple & ((spouse < 0) | eligible[np.maximum(spouse, 0)])
        # The budgets specify amounts per spouse, not per couple. For codes
        # C and D they give no separate rate, so retain the prior estimate.
        return select(
            [
                arrangement == categories.OWN_HOUSEHOLD,
                arrangement == categories.ANOTHER_PERSONS_HOUSEHOLD,
            ],
            [
                where(couple, own.COUPLE_MEMBER, own.INDIVIDUAL),
                where(couple, hosted.COUPLE_MEMBER, hosted.INDIVIDUAL),
            ],
            default=p.amount,
        )

    def formula_2021_07_01(person, period, parameters):
        # HB0001 strikes the four rates. M1804 dates the flat rate to July.
        return person.filled_array(parameters(period).gov.states.wy.health.ssp.amount)
