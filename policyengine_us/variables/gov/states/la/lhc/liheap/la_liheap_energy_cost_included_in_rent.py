from policyengine_us.model_api import *


class la_liheap_energy_cost_included_in_rent(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.LA
    label = "Louisiana LIHEAP heating and cooling cost included in rent"
    documentation = (
        "Annual heating and cooling cost of the rental unit that the rent "
        "covers, as the landlord states it on the LIHEAP Landlord Verification "
        "Form for Utilities Included in Rent (Appendix L) or as the household "
        "documents it separately from the rent. The form gives monthly costs; "
        "enter the annual total (12 times the monthly cost). Zero for "
        "households that pay all of their energy bills to a vendor."
    )
    reference = (
        # PDF pages 41-43, 101
        "https://www.lhc.la.gov/hubfs/Document%20Libraries/Energy%20Assistance/Louisiana%20LIHEAP%20Service%20Delivery%20Guide%20-%20FINAL%20-%20Effective%20April%201%2c%202026.pdf#page=41",
        # PDF pages 9, 11
        "https://liheapch.acf.gov/docs/2027/state-plans/LA_Plan_2027.pdf#page=9",
    )
