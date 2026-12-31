from policyengine_us.model_api import *


class ca_calworks_child_care_requests_part_time(Variable):
    value_type = bool
    entity = Person
    label = "Family asked for part-time CalWORKs Stage One child care"
    documentation = (
        "California authorizes full-time Stage One care for a child unless the "
        "family asks for part-time care. Enter this if it did."
    )
    definition_period = MONTH
    defined_for = StateCode.CA
    reference = "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACLs/2019/19-99.pdf#page=5"
