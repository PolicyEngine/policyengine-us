from policyengine_us.model_api import *


class me_ssp_move_report_date(Variable):
    value_type = date
    entity = Person
    label = "Maine SSP date a change in living arrangement was reported"
    definition_period = MONTH
    defined_for = StateCode.ME
    documentation = (
        "Date the recipient reported the move to the Department. Supply "
        "alongside the pre-move payment for a retroactive increase."
    )
    reference = (
        "https://web.archive.org/web/20170217194251id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-sans-extras.doc",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-11/section-144-332-11-6/",
    )
