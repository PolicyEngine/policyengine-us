from policyengine_us.model_api import *


class ne_aabd_shared_shelter_confirmed(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Confirmed Nebraska AABD sharing without relative responsibility"
    documentation = (
        "Enter true on the independent recipient for each month of sharing "
        "with a self-supporting adult child without relative responsibility. "
        "Include all sharers in the same SPM unit. False or unknown keeps "
        "the usual budget. Report verified costs in ne_aabd_verified_shelter."
    )
    reference = (
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=130",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=10",
    )

    def formula(person, period):
        # A confirmation in one month does not establish later sharing.
        return np.zeros(person.count, dtype=bool)


class ne_aabd_verified_shelter(Variable):
    value_type = float
    default_value = -1
    unit = USD
    entity = Person
    definition_period = MONTH
    label = "Nebraska AABD verified monthly shelter expense for the budget"
    documentation = (
        "Total allowable shelter before the cap, including verified "
        "client or spouse ownership expenses without duplicating escrow "
        "payments. Enter the same total for both eligible spouses. A "
        "negative value uses modeled shelter costs. In shared housing, "
        "report the recipient's verified monthly share, including zero, "
        "instead of the whole home's bill. This replaces proration."
    )
    reference = (
        # PDF pages 4-5, 12-13
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=4",
        # PDF pages 119-121
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=119",
    )
