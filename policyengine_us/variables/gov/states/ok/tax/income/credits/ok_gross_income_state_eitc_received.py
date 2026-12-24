from policyengine_us.model_api import *


class ok_gross_income_state_eitc_received(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma earned income credit received during the year, in Oklahoma gross household income"
    documentation = (
        "Oklahoma earned income credit cash this tax unit received during the "
        "calendar year, such as the refund of the credit claimed on the prior "
        "year's Oklahoma return. Form 538-S line 9 counts the credit received "
        "in the year and asks to combine the federal and Oklahoma amounts, "
        "and 68 O.S. 5012 and 2904(3) count income received. Defaults to "
        "zero: the credit claimed on this year's return (ok_eitc) is paid "
        "after the year ends, so it does not establish a receipt."
    )
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OK
    reference = (
        # 68 O.S. 5012 (sales tax credit) and 2904(3) (property tax credit):
        # income "received by all persons occupying the same household".
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93283",
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=93066",
        # 2025 Form 538-S line 9, "Earned Income Credit (EIC) received in
        # 2025 (if applicable, combine federal and Oklahoma amounts)", and the
        # definition: "Income that is exempt must be included in the year
        # received".
        # PDF pages 51-52
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=51",
        # 2022 Form 511 packet, What's new: the Oklahoma credit is refundable
        # from tax year 2022.
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2022/511-Pkt-2022.pdf#page=3",
    )
