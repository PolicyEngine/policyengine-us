from policyengine_us.model_api import *


class ok_additions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Oklahoma AGI additions to federal AGI"
    unit = USD
    definition_period = YEAR
    reference = (
        # 68 O.S. 2353(10): "taxable income" includes "any other income of such
        # taxpayer including, but not limited to, lump sum distributions as
        # defined by the Internal Revenue Code", and 2353(12)-(13) start
        # Oklahoma taxable and adjusted gross income from the federal amounts
        # "adjusted further".
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=92563",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/past-year/2021/511-Pkt-2021.pdf",
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-Pkt.pdf",
    )
    defined_for = StateCode.OK

    adds = [
        # 68 O.S. 2353(10) and Schedule 511-B line 3: lump-sum distributions
        # taxed on federal Form 4972 are not in federal AGI and are added
        # back.
        "form_4972_lumpsum_distributions",
        "ok_other_additions",
        "net_operating_loss_deduction",
    ]
