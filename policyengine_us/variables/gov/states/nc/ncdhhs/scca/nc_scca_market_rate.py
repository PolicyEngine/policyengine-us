from policyengine_us.model_api import *


class nc_scca_market_rate(Variable):
    value_type = int
    entity = Person
    label = "North Carolina Subsidized Child Care Assistance (SCCA) program market rate"
    reference = (
        "https://ncchildcare.ncdhhs.gov/Portals/0/documents/pdf/M/Market_Rates_Centers_Eff_10-1.pdf?ver=9w52alSPhmrmo0N9gGVMEw%3d%3d",
        "https://docs.google.com/spreadsheets/d/1y7p8qkiOrMAM42rtSwT_ZXeA5tzew4edNkrTXACxf4M/edit?gid=1339413807#gid=1339413807",
    )
    definition_period = MONTH
    defined_for = "nc_scca_child_eligible"

    def formula(person, period, parameters):
        rates = parameters(period).gov.states.nc.ncdhhs.scca.childcare_market_rates
        age_group = person("nc_scca_age_group", period)
        county = person.household("county_str", period.this_year)
        in_nc = person.household("state_code_str", period.this_year) == "NC"
        # All age groups cover the same counties. The vectorized lookup also
        # runs for out-of-state households and can receive an UNKNOWN county.
        has_rate = in_nc & np.isin(county, list(rates["1"]))
        safe_county = where(has_rate, county, "ALAMANCE_COUNTY_NC")
        return where(has_rate, rates[age_group][safe_county], 0)
