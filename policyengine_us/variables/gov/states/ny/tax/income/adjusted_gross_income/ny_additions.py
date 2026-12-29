from policyengine_us.model_api import *


class ny_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = "New York AGI additions"
    unit = USD
    documentation = "Additions to NY AGI over federal AGI."
    definition_period = YEAR
    reference = (
        # N.Y. Comp. Codes R. & Regs. tit. 20 § 112.2
        "https://www.law.cornell.edu/regulations/new-york/20-NYCRR-112.2",
        # N.Y. Tax Law § 612(b)(43), (43-a)
        "https://www.nysenate.gov/legislation/laws/TAX/612",
        # 2025 Form IT-225-I, A-219 and A-222
        "https://www.tax.ny.gov/pdf/2025/inc/it225i_2025.pdf#page=13",
    )
    defined_for = StateCode.NY

    adds = "gov.states.ny.tax.income.agi.additions.sources"
