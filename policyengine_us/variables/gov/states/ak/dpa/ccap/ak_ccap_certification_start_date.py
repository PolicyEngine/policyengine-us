from policyengine_us.model_api import *


class ak_ccap_certification_start_date(Variable):
    value_type = date
    default_value = date.max
    entity = SPMUnit
    label = "Start date of the current Alaska CCAP certification"
    documentation = (
        "Supply the start date of the active certification for each month to "
        "apply its income and contribution schedule. Older dates renew every "
        "twelve months, from July 2017. Since December 2026, a date after the "
        "first of a month renews after a thirteenth month. Enter the actual "
        "date if renewal was in another month. "
        "This is the certification start, not a separate filing date for an "
        "early renewal. A date after the month counts as missing. Without a "
        "date, use the published schedule if it covers all possible starts "
        "of a twelve-month certification. Otherwise use HHS median income "
        "and the earlier percentages, retaining cents in the copay, up to the "
        "earlier income limit and the published schedule above it. The earlier "
        "limit is the amount Alaska printed or the applicable share of the "
        "HHS median if lower or if Alaska listed no amount. For the "
        "twelve months from the date, a rise in income leaves the copay as it was, "
        "also after a fall that lasted more than three months. A fall of three "
        "months or less leaves the copay unchanged from October 2017 through "
        "March 2018 and since August 2019. A fall still in progress "
        "in December counts as lasting. From 2018 on, a child who turns 18 "
        "stays in the family until renewal if their age in the certification "
        "year is entered."
    )
    definition_period = MONTH
    set_input = set_input_dispatch_by_period
    defined_for = StateCode.AK
    reference = (
        "https://www.akleg.gov/statutesPDF/aac%20Title%207.pdf#page=907",
        "https://health.alaska.gov/media/igiccwuf/child-care-assistance-program-policies-and-procedures.pdf#page=203",
        "https://web.archive.org/web/20161230034943/http://dhss.alaska.gov/dpa/Documents/dpa/programs/ccare/files/CCAP-Regulation-Implementation-Plan.pdf#page=54",
        "https://content.govdelivery.com/attachments/AKDHSS/2026/12/01/file_attachments/3878494/FAMILY%20CCAP%20Policies%20and%20Procedures%20Manual%20eff120126.pdf#page=21",
    )
