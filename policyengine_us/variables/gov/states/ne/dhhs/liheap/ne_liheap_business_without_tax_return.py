from policyengine_us.model_api import *


class ne_liheap_business_without_tax_return(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = False
    label = (
        "Runs a business whose costs no usable tax return shows, for Nebraska LIHEAP"
    )
    defined_for = StateCode.NE
    documentation = (
        "Answer yes if this person's own business has costs and no usable tax "
        "return shows them. A return is usable only if the business operated "
        "for the entire calendar year before the application, so answer yes "
        "for a first-year business with costs. Enter profit or loss and costs "
        "in self_employment_income and self_employment_tax_expenses, or in "
        "sstb_self_employment_income and sstb_self_employment_tax_expenses. "
        "No or a blank answer assumes a tax return shows the costs."
    )
    reference = (
        # 476 NAC 2-002.01 incorporates 475 NAC 3-002.04(B)(i)-(iii).
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/476%20NAC%202%20%2806-26-2022%29.pdf/1747#page=1",
        # PDF pages 37-38
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=37",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20%2809-17-2024%29-202607280000.pdf#page=44",
    )
