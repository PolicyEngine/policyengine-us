from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.status._ssi_age_attainment import (
    ssi_age_reached,
    ssi_payment_deferred,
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
        # Per Minn. Stat. § 256D.44 Subd. 1: aged 65+, blind, or 18+ with a
        # disability; resource/gross/net income tests; MN resident; citizen
        # or qualified noncitizen; in a qualifying living arrangement.
        age = person("age", period.this_year)
        aged = person("is_ssi_aged", period.this_year) & ssi_age_reached(
            person, period, parameters
        )
        blind = person("is_blind", period.this_year)
        disabled_adult = (age >= 18) & person("is_ssi_disabled", period.this_year)
        arrangement = person("mn_msa_payment_category", period)
        # 256D.425 subd. 1: the person receives SSI or would except for excess
        # income. Neither holds in a month that a public institution bars.
        barred = person("ssi_public_institution_exclusion_applies", period)
        # A wait or a missing claim matters only if income leaves SSI to pay.
        ssi_after_income = person("uncapped_ssi", period) > 0
        no_ssi = person("ssi", period) <= 0
        waits = ssi_after_income & ssi_payment_deferred(person, period, parameters)
        unclaimed = (
            ssi_after_income
            & ~person("takes_up_ssi_if_eligible", period.this_year)
            & no_ssi
        )
        # For permanent residents, SSI qualification tests work quarters.
        status = person("immigration_status", period.this_year)
        too_few_quarters = (
            (status == status.possible_values.LEGAL_PERMANENT_RESIDENT)
            & ~person("is_ssi_qualified_noncitizen", period.this_year)
            & no_ssi
        )
        return (
            (arrangement != arrangement.possible_values.NONE)
            & (aged | blind | disabled_adult)
            & person("mn_msa_resource_eligible", period)
            & person("mn_msa_gross_income_eligible", period)
            & person("mn_msa_net_income_eligible", period)
            & person("is_citizen_or_legal_immigrant", period.this_year)
            & ~barred
            & ~waits
            & ~unclaimed
            & ~too_few_quarters
        )
