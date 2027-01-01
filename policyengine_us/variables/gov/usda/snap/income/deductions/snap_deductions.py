from policyengine_us.model_api import *


class snap_deductions(Variable):
    value_type = float
    entity = SPMUnit
    label = "SNAP income deductions"
    unit = USD
    documentation = "Deductions made from gross income for SNAP benefits"
    definition_period = MONTH
    reference = "https://uscode.house.gov/us/usc/t7/s2014/#e"

    adds = "gov.usda.snap.income.deductions.allowed"
