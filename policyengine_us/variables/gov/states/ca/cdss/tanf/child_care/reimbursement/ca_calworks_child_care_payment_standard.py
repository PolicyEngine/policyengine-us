from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time._care_schedule import (
    billed_time_category,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.child_care_time.ca_calworks_child_care_full_time import (
    child_full_time,
)
from policyengine_us.variables.gov.states.ca.cdss.tanf.child_care.reimbursement._rate_ceiling import (
    rate_ceiling,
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
        # The state publishes daily ceilings for full-time care only, hourly
        # ones for part-time care only, and weekly and monthly ones for both.
        unit = billed_time_category(person, period, parameters)
        full_time = child_full_time(person, period, parameters)
        full_time_ceiling = (unit == "DAILY") | (full_time & (unit != "HOURLY"))
        rate_category = np.char.add(
            np.where(full_time_ceiling, "FULL_TIME_", "PART_TIME_"), unit
        )
        return rate_ceiling(person, period, parameters, rate_category)
