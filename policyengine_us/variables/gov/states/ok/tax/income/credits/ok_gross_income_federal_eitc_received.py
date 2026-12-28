from policyengine_us.model_api import *


class ok_gross_income_federal_eitc_received(Variable):
    value_type = float
    entity = TaxUnit
    label = "Federal earned income credit received during the year, in Oklahoma gross household income"
    documentation = (
        "Federal earned income credit cash this tax unit received during the "
        "calendar year, such as the refund of the credit claimed on the prior "
        "year's return. Forms 538-S and 538-H line 9 count the credit "
        "received in the year, and 68 O.S. 5012 and 2904(3) count income "
        "received. Defaults to zero: the credit claimed on this year's return "
        "(eitc) is paid after the year ends, so it does not establish a "
        "receipt."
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
        # 2025", and the definition: "Income that is exempt must be included
        # in the year received".
        # PDF pages 51-52
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/511-Pkt-2025.pdf#page=51",
        # 2025 Form 538-H line 9, "Earned Income Credit (EIC) received in
        # 2025".
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2025/538-H-2025.pdf#page=1",
    )
