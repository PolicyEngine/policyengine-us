from policyengine_us.model_api import *


class mt_certified_child_disability_percentage(Variable):
    value_type = float
    entity = Person
    label = (
        "Montana dependent child's certified permanent whole-body disability percentage"
    )
    documentation = (
        "For a dependent child of the filer or spouse, enter the percentage "
        "certified by a physician (50 for 50 percent), or zero if uncertified. "
        "Leave blank for unknown status to retain the disability proxy."
    )
    default_value = -1
    definition_period = YEAR
    defined_for = StateCode.MT
    reference = "https://mca.legmt.gov/bills/2019/mca/title_0150/chapter_0300/part_0210/section_0160/0150-0300-0210-0160.html"
