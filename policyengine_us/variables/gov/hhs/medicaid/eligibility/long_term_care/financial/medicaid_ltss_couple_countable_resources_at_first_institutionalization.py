from policyengine_us.model_api import *


class medicaid_ltss_couple_countable_resources_at_first_institutionalization(Variable):
    value_type = float
    entity = Person
    label = "Medicaid LTSS couple countable resources at first institutionalization"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Trusted historical snapshot for Texas, Delaware, New Jersey, Ohio, "
        "Oregon, Alabama, Indiana, Idaho, Arizona, Tennessee, New Mexico, "
        "South Dakota (ARSD 67:46:07:02; SDCL § 28-6-17), Oklahoma "
        "(OAC 317:35-19-21(a)(3)(B)), Kentucky (907 KAR 20:035), and "
        "Arkansas (AR MS H-200) of the couple's "
        "total countable "
        "resources at the beginning of the first continuous period of "
        "institutionalization (42 USC 1396r-5(c)(1)(A) and (f)(2)). The same "
        "snapshot should be supplied in each modeled month; omitting it "
        "defaults to zero and yields the applicable CSRA floor. Washington "
        "instead uses "
        "wa_medicaid_ltss_couple_countable_resources_at_most_recent_institutionalization, "
        "measured for the most recent continuous period. The model does not "
        "reconstruct or adjudicate the snapshot."
    )
    reference = "https://www.law.cornell.edu/uscode/text/42/1396r-5"
