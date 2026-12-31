from policyengine_us.model_api import *
from policyengine_us.tools.geography.county_helpers import county_has_state_suffix
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time._care_schedule import (
    billed_time_category,
)
from policyengine_us.variables.household.expense.childcare.childcare_provider_county import (
    childcare_county_str,
)


class ca_calworks_child_care_payment_standard(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs Child Care Payment Standard"
    documentation = (
        "California sets Regional Market Rate ceilings by the county where care "
        "is provided. This variable reads childcare_provider_county, or the "
        "family's county if that isn't entered. With neither, or an UNKNOWN "
        "county, it reads Los Angeles County's ceilings."
    )
    unit = USD
    definition_period = MONTH
    defined_for = "ca_calworks_child_care_child_age_eligible"
    reference = (
        "https://rcscc.adm.dss.ca.gov/index.aspx",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=10374.5.&lawCode=WIC",
        "https://www.law.cornell.edu/regulations/california/5-CCR-18074.2",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.child_care.rate_ceilings
        provider = person("ca_calworks_child_care_provider_category", period)
        # The state publishes daily ceilings for full-time care only, hourly
        # ones for part-time care only, and weekly and monthly ones for both.
        unit = billed_time_category(person, period, parameters)
        full_time = person("ca_calworks_child_care_full_time", period)
        full_time_ceiling = (unit == "DAILY") | (full_time & (unit != "HOURLY"))
        rate_category = np.char.add(
            np.where(full_time_ceiling, "FULL_TIME_", "PART_TIME_"), unit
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
        age = np.floor(person("age", period.this_year))
        center = provider == provider.possible_values.CHILD_CARE_CENTER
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
