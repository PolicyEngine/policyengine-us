from policyengine_us.model_api import *


class ctc_qualifying_children(Variable):
    value_type = int
    entity = TaxUnit
    label = "CTC-qualifying children"
    documentation = (
        "Count of children for whom the filer can claim the Child Tax Credit. "
        "Children whose filer fails the identification requirements of IRC "
        "24(e)(2) or 24(h)(7)(A)(i) are not counted."
    )
    definition_period = YEAR
    reference = (
        "https://uscode.house.gov/us/usc/t26/s24/#c",
        "https://uscode.house.gov/us/usc/t26/s24/#h-7",
    )

    adds = ["ctc_qualifying_child"]
