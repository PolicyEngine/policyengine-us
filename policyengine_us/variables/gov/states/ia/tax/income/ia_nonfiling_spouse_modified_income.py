from policyengine_us.model_api import *


class ia_nonfiling_spouse_modified_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa modified income of a nonfiling spouse"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.IA
    # PDF pages 7, 12
    reference = "https://revenue.iowa.gov/media/4435/download?inline#page=7"
    documentation = (
        "Iowa asks separate filers to report their spouse's net income from "
        "all sources, including Iowa's add-backs, on the return. Without a "
        "linked return, the model counts the spouse as having no income until "
        "you enter it. Spouse income can change the low-income exemption, "
        "the tax reduction and the alternate tax. The model compares the "
        "couple's payable alternate tax with the "
        "filer's regular tax alone, so model a spouse who owes regular tax as a "
        "linked separate return."
    )
