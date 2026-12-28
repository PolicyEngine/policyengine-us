from policyengine_us.model_api import *


class ia_cca_in_home_half_days_per_week(Variable):
    value_type = float
    entity = SPMUnit
    label = "Iowa CCA weekly half days of in-home care for the family"
    definition_period = YEAR
    default_value = -1
    defined_for = StateCode.IA
    documentation = """
    Count overlapping half days once across children. A value of -1 leaves
    the schedule unknown, so the longest child's schedule is used. A single
    entry cannot allocate care between two applications in the same unit.
    """
    reference = "https://hhs.iowa.gov/media/3816/download#page=111"
