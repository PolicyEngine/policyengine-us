from policyengine_us.model_api import *
import pandas as pd


class SNAPRegion(Enum):
    CONTIGUOUS_US = "Contiguous US"
    AK_URBAN = "Alaska (urban)"
    AK_RURAL_1 = "Alaska (rural 1)"
    AK_RURAL_2 = "Alaska (rural 2)"
    GU = "Guam"
    HI = "Hawaii"
    VI = "Virgin Islands"


class snap_region(Variable):
    value_type = Enum
    possible_values = SNAPRegion
    default_value = SNAPRegion.CONTIGUOUS_US
    entity = Household
    definition_period = YEAR
    label = "SNAP region"
    documentation = (
        "Puerto Rico uses CONTIGUOUS_US only as a placeholder for regional "
        "lookups. It does not set a benefit because is_snap_eligible excludes "
        "households in Puerto Rico."
    )

    def formula(household, period):
        state_group = household("state_group", period)
        mapped_values = (
            pd.Series(state_group.decode_to_str())
            .map(
                {
                    "AK": SNAPRegion.AK_URBAN,
                    "PR": SNAPRegion.CONTIGUOUS_US,
                    **{key: value for key, value in SNAPRegion._member_map_.items()},
                }
            )
            .values
        )
        return SNAPRegion.encode(mapped_values)
