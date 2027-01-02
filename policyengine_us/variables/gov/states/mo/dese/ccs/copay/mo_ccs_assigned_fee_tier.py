from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


class mo_ccs_assigned_fee_tier(Variable):
    value_type = int
    entity = SPMUnit
    label = "Missouri Child Care Subsidy assigned sliding fee tier"
    definition_period = MONTH
    quantity_type = STOCK
    defined_for = StateCode.MO
    # Core fills omitted entries in a month's input array with this value.
    default_value = -2
    documentation = (
        "Sliding fee tier assigned to an enrolled family. Tier 0 is the annual "
        "minimum, 1–7 are traditional care and 8–10 are transitional care. "
        "Set -1 to calculate a new fee at renewal or adjustment. Omitted "
        "or out-of-range entries leave the family's last assignment in effect."
    )
    reference = "https://dese.mo.gov/childhood/child-care-subsidy/child-care-subsidy-rates-and-sliding-fees"


def latest_assigned_fee_tier(spm_unit, period):
    variable = "mo_ccs_assigned_fee_tier"
    simulation = spm_unit.simulation
    holder = simulation.get_holder(variable)
    assigned = np.full(spm_unit.count, -1, dtype=int)
    # A month's input may change only some families' awards. Apply each
    # valid change in order, including explicit resets and tier zero.
    tiers = set(holder.get_input_periods(simulation.branch_name))
    enrollment = "mo_ccs_enrolled"
    months = set(
        simulation.get_holder(enrollment).get_input_periods(simulation.branch_name)
    )
    for month in sorted(tiers.union(months)):
        if month.start > period.start:
            break
        # An explicit break ends the previous award. A blank in another
        # family's input month leaves it intact. Apply new assignments last.
        if month in months and np.any(assigned >= 0):
            ended = reported(spm_unit, enrollment, month) & ~spm_unit(enrollment, month)
            assigned = where(ended, -1, assigned)
        if month not in tiers:
            continue
        change = spm_unit(variable, month)
        assigned = where((change >= -1) & (change <= 10), change, assigned)
    return assigned
