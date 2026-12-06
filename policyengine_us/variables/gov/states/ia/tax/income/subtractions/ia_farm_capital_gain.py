from policyengine_us.model_api import *


class ia_farm_capital_gain(Variable):
    value_type = float
    entity = Person
    label = "Iowa net capital gain qualifying for the farm capital gain deduction"
    unit = USD
    definition_period = YEAR
    documentation = (
        "Net capital gain, from 2023, from the sale of real property used in a "
        "farming business, or of cattle, horses or other breeding livestock, "
        "that meets the holding-period, material-participation, retired-farmer "
        "or farm-income tests of Iowa Code 422.7(13) and (44) (IA 100A line 13, "
        "IA 100G Part VIII line 3 and IA 100H line 7)."
    )
    reference = (
        "https://www.legis.iowa.gov/docs/code/422.7.pdf#page=4",
        "https://www.legis.iowa.gov/docs/code/422.7.pdf#page=12",
        "https://revenue.iowa.gov/media/4388/download?inline=#page=2",
        "https://revenue.iowa.gov/media/4394/download?inline=#page=7",
        "https://revenue.iowa.gov/media/4395/download?inline=#page=4",
    )
    defined_for = StateCode.IA
