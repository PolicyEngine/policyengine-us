from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ut.dwf.ccap.rates.ut_ccap_age_group import (
    UTCCAPAgeGroup,
)


class ut_ccap_market_rate(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Utah CCAP maximum monthly market rate per child"
    definition_period = MONTH
    defined_for = "ut_ccap_eligible_child"
    reference = (
        "https://jobs.utah.gov/occ/provider/table30824.pdf",
        "https://jobs.utah.gov/occ/provider/r986700.pdf#page=6",
        "https://jobs.utah.gov/occ/ccdfplan.pdf#page=61",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ut.dwf.ccap.rates
        provider_type = person("ut_ccap_provider_type", period)
        age_group = person("ut_ccap_age_group", period)
        rates = p.market_rate[provider_type]
        approved = person("ut_ccap_special_needs_approved", period)
        # Approved care for children ages two and older uses the infant cap
        # for the same provider tier.
        use_infant_rate = approved & (age_group != UTCCAPAgeGroup.UNDER_TWO)
        return where(use_infant_rate, rates.UNDER_TWO, rates[age_group])
