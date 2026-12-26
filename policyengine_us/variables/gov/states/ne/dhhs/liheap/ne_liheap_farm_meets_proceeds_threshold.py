from policyengine_us.model_api import *


class ne_liheap_farm_meets_proceeds_threshold(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    default_value = True
    label = "Nebraska LIHEAP farm gross proceeds of at least $1,000 a year"
    documentation = (
        "Whether this person's farm has annual gross proceeds of at least "
        "$1,000. The default assumes most farms reporting a loss on Schedule F "
        "sell at least that much. Set to false for a smaller farm."
    )
    defined_for = StateCode.NE
    # 475 NAC 3-002.04(B)(iv) and 7 CFR 273.11(a)(2)(ii).
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/475%20NAC%203%20%2807-28-2026%29.pdf#page=38",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/historical-chapter-pdfs/475%20NAC%203%20(09-17-2024)-202607280000.pdf#page=44",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(a)(2)(ii)",
    )
