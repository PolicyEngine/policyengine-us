from policyengine_us.model_api import *


class hi_oss_temporary_facility_absence(Variable):
    value_type = bool
    entity = Person
    label = "Temporary facility absence of an established Hawaii OSS couple member"
    definition_period = MONTH
    defined_for = StateCode.HI
    reference = "https://secure.ssa.gov/apps10/poms.nsf/lnx/0502005050#b"
    documentation = (
        "Set for the institutionalized spouse when the separation qualifies "
        "as temporary. Facility residence alone does not establish intent to return."
    )
