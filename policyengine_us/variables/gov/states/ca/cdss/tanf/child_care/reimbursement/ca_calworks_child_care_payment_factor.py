from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care._newest_category import (
    newest_category,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time._care_schedule import (
    billed_time_category,
)


class ca_calworks_child_care_payment_factor(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs Child Care payment factor"
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = (
        "https://rcscc.adm.dss.ca.gov/index.aspx",
        "https://www.law.cornell.edu/regulations/california/5-CCR-18075.1",
    )

    def formula(person, period, parameters):
        time_category = billed_time_category(person, period, parameters)
        return adjustment_factor(person, period, parameters, time_category)


def adjustment_factor(person, period, parameters, time_category):
    """The adjustment to the ceiling for care billed in the time category."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.rate_ceilings
    factor_category = newest_category(
        person, "ca_calworks_child_care_factor_category", period
    )
    provider = newest_category(
        person, "ca_calworks_child_care_provider_category", period
    )
    # 5 CCR 18075.1(a) limits the evening and weekend factors to licensed
    # providers and leaves out care paid by the hour.
    evening_factor_applies = (provider != "LICENSE_EXEMPT") & (
        time_category != "HOURLY"
    )
    return select(
        [
            evening_factor_applies & (factor_category == "EVENING_AND_WEEKEND_I"),
            evening_factor_applies & (factor_category == "EVENING_AND_WEEKEND_II"),
            factor_category == "EXCEPTIONAL_NEEDS",
            factor_category == "SEVERELY_DISABLED",
        ],
        [
            p.evening_or_weekend_I,
            p.evening_or_weekend_II,
            p.exceptional_needs,
            p.severely_disabled,
        ],
        default=1,
    )
