from policyengine_us.model_api import *


class ia_net_operating_loss_carryover(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa net operating loss carried over from a tax year before 2023"
    unit = USD
    definition_period = YEAR
    documentation = "Enter the positive amount claimed on IA 1040 Schedule 1 line 17B."
    defined_for = "ia_income_tax_base_applies"
    reference = "https://revenue.iowa.gov/media/4152/download?inline#page=70"
