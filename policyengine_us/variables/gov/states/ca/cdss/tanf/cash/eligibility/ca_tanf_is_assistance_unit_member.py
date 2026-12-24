from policyengine_us.model_api import *


class ca_tanf_is_assistance_unit_member(Variable):
    value_type = bool
    entity = Person
    label = "California CalWORKs assistance unit member"
    definition_period = YEAR
    default_value = True
    defined_for = StateCode.CA
    reference = (
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/23EAS.pdf#page=20",
        "https://www.cdss.ca.gov/ord/entres/getinfo/pdf/10EAS.pdf#page=48",
    )

    def formula(person, period, parameters):
        # Per MPP 82-832.1(d), a person who receives SSI/SSP is excluded from
        # the assistance unit by law, and per MPP 44-133.21 their aid payment
        # and income are left out of the AU's income and grant computation.
        # Reported receipt (receives_ssi) also excludes, covering people the
        # model computes as $0. The California state supplement covers
        # people paid SSP without a federal SSI payment.
        # NOTE: CalWORKs is computed annually, so an ssi or state supplement
        # amount in any month excludes the person for the whole year. A yearly
        # read of the monthly receives_ssi flag gives December alone.
        receives_ssi = (person("ssi", period) > 0) | (
            add(person, period, ["receives_ssi"]) > 0
        )
        receives_ssp = person("ca_state_supplement_person", period) > 0
        return ~(receives_ssi | receives_ssp)
