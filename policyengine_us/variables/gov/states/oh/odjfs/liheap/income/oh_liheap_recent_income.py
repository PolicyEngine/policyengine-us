from policyengine_us.model_api import *


class oh_liheap_recent_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = YEAR
    unit = USD
    defined_for = StateCode.OH
    label = "Ohio HEAP countable household income in the last 30 days"
    documentation = (
        "Countable household income received in the last 30 days, in dollars, "
        "after the same exclusions and deductions as annual Ohio HEAP income. "
        "Enter zero for no income. Leave this blank to use the last 12 "
        "months, which is right when income is steady. Also leave it blank if "
        "anyone in the household reported self-employment on their latest tax "
        "return, because Ohio then uses the last 12 months. For "
        "self-employment that is not on that return, enter the amount of the "
        "last 30 days. For seasonal income and other countable income, such "
        "as retirement account withdrawals, settlements, interest, dividends "
        "and capital gains, enter 30 days' worth of the 12-month amount as an "
        "approximation. Enter the year's income as well: the lower of the two "
        "counts, and a year without income entries counts as no income. The "
        "entry counts only for the year it is entered for."
    )
    default_value = -1
    reference = (
        "https://www.clevelandohio.gov/sites/clevelandohio/files/aging/Home%20repair%20Applications/2025-2026_HEAP_application_B_W.pdf#page=1",
        "https://liheapch.acf.gov/docs/2027/manuals/OH_PolicyManual_2027.pdf#page=6",
        "https://liheapch.acf.gov/docs/2027/manuals/OH_PolicyManual_2027.pdf#page=7",
        "https://liheapch.acf.gov/docs/2027/manuals/OH_PolicyManual_2027.pdf#page=9",
    )
