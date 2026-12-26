from policyengine_us.model_api import *
from policyengine_us.tools.geography.county_helpers import county_has_state_suffix
from policyengine_us.variables.household.demographic.geographic.county.county_str import (
    household_county_str,
)


class ca_calworks_child_care_payment_standard(Variable):
    value_type = float
    entity = Person
    label = "California CalWORKs Child Care Payment Standard"
    documentation = (
        "California sets Regional Market Rate ceilings by the county where care "
        "is provided. The model has no provider location, so this variable reads "
        "the household's county instead. Without a county or county FIPS input, "
        "the county variable gives the state's alphabetically first county, "
        "Alameda. An UNKNOWN county reads Los Angeles County's ceilings."
    )
    unit = USD
    definition_period = MONTH
    defined_for = "ca_calworks_child_care_child_age_eligible"
    reference = (
        "https://rcscc.adm.dss.ca.gov/index.aspx",
        "https://leginfo.legislature.ca.gov/faces/codes_displaySection.xhtml?sectionNum=10374.5.&lawCode=WIC",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.ca.cdss.tanf.child_care.rate_ceilings
        provider = person("ca_calworks_child_care_provider_category", period)
        rate_category = person("ca_calworks_child_care_rate_category", period)
        age = person("age", period.this_year)
        # defined_for doesn't stop the lookup from running for households in
        # other states, and the tables list California's 58 counties only.
        county = household_county_str(person.household, period.this_year)
        in_california = county_has_state_suffix(county, "CA")
        county = np.where(in_california, county, "LOS_ANGELES_COUNTY_CA")

        # Each lookup copies the rest of the table for every person, so narrow
        # the 58 counties first.
        def ceiling(age_group):
            return p.standard[age_group][county][provider][rate_category]

        return select(
            [age < p.age_threshold.lower, age > p.age_threshold.higher],
            [ceiling("younger"), ceiling("older")],
            default=ceiling("middle"),
        )
