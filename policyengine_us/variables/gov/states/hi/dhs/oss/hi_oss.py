from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._ssi_state_supplement import (
    ssi_state_supplement,
)


class hi_oss(Variable):
    value_type = float
    entity = Person
    label = "Hawaii Optional State Supplementation"
    unit = USD
    definition_period = MONTH
    defined_for = "hi_oss_eligible"
    reference = (
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415200SF",
        "https://secure.ssa.gov/POMS.NSF/lnx/0501415057",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0501415058#e",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-T/section-416.2025",
        "https://www.ecfr.gov/current/title-20/chapter-III/part-416/subpart-T/section-416.2020",
        "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502001010",
    )

    def formula(person, period, parameters):
        arrangement = person("hi_oss_living_arrangement", period)
        rates = parameters(period).gov.states.hi.dhs.oss.payment
        return ssi_state_supplement(
            person,
            period,
            parameters,
            rates.individual.amount[arrangement],
            rates.couple.amount[arrangement],
            federal_payment_rules=True,
            joint=person("hi_oss_couple_rate_applies", period),
        )
