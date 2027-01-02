from policyengine_us.model_api import *


class mt_tanf_related_child(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = "Child counted as a relative for Montana TANF"
    documentation = (
        "Enter true for a child whom Montana counts as a relative although "
        "is_related_to_head_or_spouse is false, such as a first cousin, a "
        "first cousin once removed, a relative of a former spouse, a "
        "half-sibling or a stepsibling of another child in the home."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/montana/Mont-Admin-r-37.78.103",
        "https://dphhs.mt.gov/assets/hcsd/tanfmanual/TANF201107012021.pdf#page=1",
    )
    defined_for = StateCode.MT
