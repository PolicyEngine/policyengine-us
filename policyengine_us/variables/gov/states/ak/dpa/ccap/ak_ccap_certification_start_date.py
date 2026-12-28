from policyengine_us.model_api import *


class ak_ccap_certification_start_date(Variable):
    value_type = date
    default_value = date.max
    entity = SPMUnit
    label = "Start date of the current Alaska CCAP certification"
    documentation = (
        "Supply the start date of the active certification for each month to "
        "apply its income and contribution schedule. Update it at renewal. "
        "This is the certification start, not a separate filing date for an "
        "early renewal. A date after the month counts as missing. Without a "
        "date, use the published schedule if it covers all possible starts "
        "of a twelve-month certification. Otherwise use HHS median income "
        "and the earlier percentages, retaining cents in the copay, up to the "
        "earlier income limit and the published schedule above it. For the "
        "twelve months from the date, a rise in income leaves the copay as it was, "
        "also after a fall that lasted more than three months."
    )
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=907",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=203",
    )
