from policyengine_us.model_api import *


class ri_ccap_works_in_child_care(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Works in licensed child care for Rhode Island CCAP"
    defined_for = StateCode.RI
    documentation = (
        "Enter true for a parent working at least 20 hours per week at a "
        "licensed child care center or home. Enter that parent's weekly hours "
        "as well. A parent who doesn't claim the child also needs the child's "
        "parent_1_id or parent_2_id. The higher entry limit and fee waiver "
        "apply from August "
        "2023 through July 2030. They wait while an adult dependent who "
        "neither works 20 hours nor studies full time may be the child's other "
        "parent. The child's parent_1_id and parent_2_id settle that. "
        "Enter a value every month, including false "
        "for each month after the job ends, because a blank month can repeat "
        "the last entry."
    )
    reference = (
        "https://webserver.rilegislature.gov/Statutes/TITLE40/40-5.2/40-5.2-20.htm"
    )
