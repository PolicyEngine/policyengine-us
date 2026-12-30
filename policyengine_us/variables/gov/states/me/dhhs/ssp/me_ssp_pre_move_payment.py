from policyengine_us.model_api import *


class me_ssp_pre_move_payment(Variable):
    value_type = float
    entity = Person
    label = "Maine SSP monthly payment before a change in living arrangement"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.ME
    documentation = (
        "Previous award for a continuing recipient. Enter each affected "
        "month from the move with the report date for an increase or the date "
        "of the required adverse action notice for a decrease."
    )
    reference = (
        "https://web.archive.org/web/20170217194251id_/https://www1.maine.gov/sos/cec/rules/10/144/ch332/144c332-sans-extras.doc",
        "https://regulations.justia.com/states/maine/10/144/chapter-332/part-11/section-144-332-11-6/",
    )

    def formula(person, period, parameters):
        # An old move must not override the start rule on a new application.
        return 0
