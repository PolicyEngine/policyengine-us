from policyengine_us.model_api import *


class ak_ssp_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Alaska Adult Public Assistance eligible"
    definition_period = MONTH
    defined_for = StateCode.AK
    reference = (
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ak.pdf#page=1",
        "https://www.akleg.gov/basis/statutes.asp#47.25.430",
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=824",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ak.dpa.ssp.eligibility
        return (
            person("is_ssi_eligible", period)
            & (person("age", period.this_year) >= p.age_threshold)
            & ~person.household("ak_ssp_excluded_institutional_setting", period)
        )

    # The modeled income-standard series begins in 2018.
    def formula_2018(person, period, parameters):
        p = parameters(period).gov.states.ak.dpa.ssp.income_eligibility_standard
        claim_type = person("ak_ssp_claim_type", period)
        claim_types = claim_type.possible_values
        both = claim_type == claim_types.COUPLE_BOTH_ELIGIBLE
        one = claim_type == claim_types.COUPLE_ONE_ELIGIBLE

        arrangement = person("ak_ssp_living_arrangement", period)
        another_household = (
            arrangement == arrangement.possible_values.HOUSEHOLD_OF_ANOTHER
        )
        independent_limit = select(
            [both, one], [p.couple / 2, p.one_eligible], default=p.individual
        )
        another_household_limit = select(
            [both, one],
            [p.couple_in_another_household / 2, p.one_eligible_in_another_household],
            default=p.individual_in_another_household,
        )
        income_limit = where(
            another_household, another_household_limit, independent_limit
        )
        countable_income = person("ak_ssp_countable_income", period)
        return ak_ssp_eligible.formula(person, period, parameters) & (
            countable_income <= income_limit
        )
