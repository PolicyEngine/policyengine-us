from policyengine_us.model_api import *


class tx_ccs_recurring_workers_compensation(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    label = "Texas CCS monthly recurring workers' compensation"
    unit = USD
    defined_for = StateCode.TX
    documentation = (
        "Supply the average monthly amount of recurring workers' compensation "
        "for each month it applies, using the payment frequency. Exclude "
        "one-time settlements and other nonrecurring insurance payments."
    )
    reference = (
        "https://www.twc.texas.gov/sites/default/files/ogc/docs/rules-chapter-809-child-care-services-twc.pdf#page=28",  # 40 TAC §809.44(b)(20) and (c)
        "https://www.twc.texas.gov/sites/default/files/wf/docs/child-care-services-guide-twc.pdf#page=82",  # D-107.e
    )

    def formula(person, period):
        # A payment reported for one month does not carry into other months.
        return person.empty_array()
