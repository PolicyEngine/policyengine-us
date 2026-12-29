from policyengine_us.model_api import *
from policyengine_us.variables.gov.aca.eligibility.is_aca_coverage_family_member import (
    pays_premium_in_ptc_coverage_family,
)


class is_aca_ptc_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Person is eligible for ACA premium tax credit and pays ACA premium"
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s36B/#c-1",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-2#b",
        "https://www.law.cornell.edu/cfr/text/26/1.36B-3#f",
    )
    documentation = (
        "Meets the premium tax credit's conditions and adds a premium to its "
        "benchmark. A child beyond the policy's three oldest children pays no "
        "premium of its own, but counts here if older children on the policy "
        "are outside the coverage family, such as children whose immigration "
        "status bars the credit."
    )

    def formula(person, period, parameters):
        return pays_premium_in_ptc_coverage_family(person, period, parameters) & person(
            "is_aca_ptc_eligible_before_premium", period
        )
