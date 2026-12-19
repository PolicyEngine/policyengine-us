import json
from math import fsum, isfinite

from policyengine_us.model_api import *


class wy_power_countable_real_estate_equity(Variable):
    value_type = float
    entity = SPMUnit
    label = "Wyoming POWER countable real estate equity"
    unit = USD
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.WY
    reference = (
        "https://wyoleg.gov/statutes/compress/title42.pdf#page=26",  # W.S. 42-2-202(d)(v)
        "https://dfs.wyo.gov/about/policy-manuals/snap-and-power-policy-manual/",  # §§801, 802, 806
    )
    documentation = (
        "Optionally supply the sum of the positive equity of each nonexempt "
        "parcel available to the assistance unit on the first day of the month, "
        "including applicable spouse and parent assets. For each parcel, subtract "
        "its own legal encumbrances from the average of two fair-market-value "
        "appraisals or estimates. Exclude the occupied home and connected land. "
        "If parcel equities are reported separately, the resource test uses "
        "those amounts."
    )


def countable_real_estate_equity(spm_unit, period):
    precomputed_equity = spm_unit("wy_power_countable_real_estate_equity", period)
    countable_equity = max_(precomputed_equity, 0).astype(np.float64)
    parcel_input = "wy_power_nonexempt_parcel_equities"
    if not has_input_for_period(spm_unit.simulation, parcel_input, period):
        return countable_equity

    parcel_reports = spm_unit(parcel_input, period)
    for unit_index in np.flatnonzero(parcel_reports != ""):
        parcels = json.loads(parcel_reports[unit_index], parse_int=float)
        if not isinstance(parcels, list) or any(
            not isinstance(equity, float) or not isfinite(equity) for equity in parcels
        ):
            raise ValueError(
                "wy_power_nonexempt_parcel_equities must be a JSON array "
                "of finite numbers."
            )
        countable_equity[unit_index] = fsum(max(equity, 0) for equity in parcels)
    return countable_equity
