from policyengine_us.model_api import *


class me_ssp_move_notice_date(Variable):
    value_type = date
    entity = Person
    label = "Maine SSP mailing date of notice of a reduction after a move"
    definition_period = MONTH
    defined_for = StateCode.ME
    documentation = (
        "Date the Department mailed the adverse action notice. Enter for "
        "a move that requires timely notice, alongside the prior payment."
    )
    reference = (
        "https://web.archive.org/web/20170217194251id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-sans-extras.doc",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-11/section-144-332-11-6/",
    )
