from policyengine_us.model_api import *


class md_529_total_includes_dependents(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Maryland 529 total includes dependents' own contributions"
    documentation = (
        "Select this if the 529 total you entered includes the dependents' "
        "own contributions. Enter those amounts on the dependents. Leave "
        "this blank for a filers-only total or an automatically summed total. "
        "If a filers-only total happens to equal all recorded contributions, "
        "enter each filer's own contribution as well."
    )
    definition_period = YEAR
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/mgawebsite/Laws/StatuteText"
        "?article=gtg&section=10-208"
    )
