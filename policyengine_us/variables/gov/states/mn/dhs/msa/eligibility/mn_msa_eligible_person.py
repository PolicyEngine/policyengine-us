from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_reached,
)


class mn_msa_eligible_person(Variable):
    value_type = bool
    entity = Person
    label = "Eligible person for Minnesota Supplemental Aid"
    definition_period = MONTH
    defined_for = StateCode.MN
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/256D.425",
        "https://www.revisor.mn.gov/statutes/cite/256D.44",
        "https://www.house.mn.gov/hrd/pubs/pap_MSA.pdf#page=2",
    )

    def formula(person, period, parameters):
        # Per Minn. Stat. § 256D.425 Subd. 1: aged 65+, blind, or 18+ with a
        # disability; resource/gross/net income tests; MN resident; citizen
        # or qualified noncitizen; in a qualifying living arrangement.
        age = person("age_in_month", period)
        p = parameters(period).gov.states.mn.dhs.msa.eligibility
        aged = (
            age >= parameters(period).gov.ssa.ssi.eligibility.aged_threshold
        ) & ssi_age_reached(person, period, parameters)
        blind = person("is_blind", period.this_year)
        disabled_adult = (age >= p.disabled_minimum_age) & person(
            "is_ssi_disabled", period.this_year
        )
        arrangement = person("mn_msa_payment_category", period)
        # 256D.425 subd. 1: the person receives SSI or would except for excess
        # income. Neither holds in a month that a public institution bars.
        barred = person("ssi_public_institution_exclusion_applies", period)
        return (
            (arrangement != arrangement.possible_values.NONE)
            & (aged | blind | disabled_adult)
            & person("mn_msa_resource_eligible", period)
            & person("mn_msa_gross_income_eligible", period)
            & person("mn_msa_net_income_eligible", period)
            & person("is_citizen_or_legal_immigrant", period.this_year)
            & ~barred
        )
