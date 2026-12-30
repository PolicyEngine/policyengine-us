from policyengine_us.model_api import *


class pa_property_tax_or_rent_rebate_in_pittsburgh_or_scranton(Variable):
    value_type = bool
    entity = Household
    label = "Pennsylvania rebate home in Pittsburgh or Scranton"
    definition_period = YEAR
    default_value = False
    defined_for = StateCode.PA
    # Taxpayer Relief Act, section 704
    reference = "https://www.legis.state.pa.us/WU01/LI/LI/US/HTM/2006/1/0001..HTM"
