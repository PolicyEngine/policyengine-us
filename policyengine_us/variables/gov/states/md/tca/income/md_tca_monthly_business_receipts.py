from policyengine_us.model_api import *


class md_tca_monthly_business_receipts(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    default_value = -1
    # Keep a default stored for the year at -1 in every month.
    quantity_type = STOCK
    defined_for = StateCode.MD
    label = "Gross business receipts in the month for Maryland TCA"
    documentation = (
        "Enter each month's gross business receipts, including zero for a month "
        "without receipts. A blank month or -1 uses md_tca_business_receipts "
        "for the year or, if unavailable, nonnegative net profit."
    )
    reference = "https://dhs.maryland.gov/documents/FIA/Manuals/Temporary-Cash-Assistance-Manual/0900-Financial-Eligibility/0902%20TCA%20Earned%20Income%20rev%2011.22.doc"

    def formula(person, period, parameters):
        # A blank month uses the annual estimate, even after a reported month.
        return person.filled_array(-1)
