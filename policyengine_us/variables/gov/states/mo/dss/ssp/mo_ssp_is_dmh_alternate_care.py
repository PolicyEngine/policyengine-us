from policyengine_us.model_api import *


class mo_ssp_is_dmh_alternate_care(Variable):
    value_type = bool
    entity = Person
    label = "In a Missouri Department of Mental Health alternate care placement"
    definition_period = MONTH
    defined_for = StateCode.MO
    reference = "https://dssmanuals.mo.gov/supplemental-aid-to-the-blind/0415-000-00/0415-005-00/0415-005-05/"
