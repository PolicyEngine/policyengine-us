from policyengine_us.model_api import *


class ca_infant_supplement_primary_custody_parent_id(Variable):
    value_type = int
    entity = Person
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    label = "Person ID of the child's primary physical custodian for the California infant supplement"
    documentation = (
        "Supply on the child when both linked parents receive foster care. "
        "Use the co-resident parent's person_id. When custody is unknown, "
        "the first linked eligible parent determines the rate."
    )
    reference = "https://www.cdss.ca.gov/Portals/9/Additional-Resources/Letters-and-Notices/ACINs/2020/I-10_20.pdf#page=3"
