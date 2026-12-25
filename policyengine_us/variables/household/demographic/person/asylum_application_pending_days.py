from policyengine_us.model_api import *


class asylum_application_pending_days(Variable):
    value_type = int
    entity = Person
    definition_period = YEAR
    label = "Days the asylum application has been pending at the start of the year"
    reference = (
        "https://downloads.cms.gov/cmsgov/archived-downloads/smdl/downloads/sho10006.pdf#page=3",
    )
