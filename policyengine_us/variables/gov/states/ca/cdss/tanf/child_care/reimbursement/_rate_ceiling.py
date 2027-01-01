from policyengine_us.model_api import *
from policyengine_us.tools.geography.county_helpers import county_has_state_suffix
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care._newest_category import (
    newest_category,
)
from policyengine_us.variables.household.demographic.age.age_in_month import (
    each_age_in_month,
)
from policyengine_us.variables.household.expense.childcare.childcare_provider_county import (
    childcare_county_str,
)


def rate_ceiling(person, period, parameters, rate_category):
    """The county's ceiling for the child's provider, age and rate category."""
    p = parameters(period).gov.states.ca.cdss.tanf.child_care.rate_ceilings
    provider = newest_category(
        person, "ca_calworks_child_care_provider_category", period
    )
    # defined_for doesn't stop the lookup from running for households in
    # other states, and the tables list California's 58 counties only.
    county = childcare_county_str(person, period)
    in_california = county_has_state_suffix(county, "CA")
    county = np.where(in_california, county, "LOS_ANGELES_COUNTY_CA")

    # Each lookup copies the rest of the table for every person, so narrow
    # the 58 counties first.
    def ceiling(age_group):
        return p.standard[age_group][county][provider][rate_category]

    # "2 through 5 Years" runs to the sixth birthday.
    age = np.floor(each_age_in_month(person, period))
    center = provider == "CHILD_CARE_CENTER"
    school_age_classroom = center & person(
        "ca_calworks_child_care_in_school_age_classroom", period
    )
    return select(
        [
            age < p.age_threshold.lower,
            (age > p.age_threshold.higher) | school_age_classroom,
        ],
        [ceiling("younger"), ceiling("older")],
        default=ceiling("middle"),
    )
