from policyengine_us.model_api import *
from policyengine_us.tools.own_entries import reported


def family_sanction(spm_unit, period):
    """Carry each family's last reported status, including an explicit UNKNOWN."""
    name = "dc_tanf_work_sanction"
    status = spm_unit(name, period)
    sim = spm_unit.simulation
    inputs = sim.get_holder(name).get_input_periods(sim.branch_name)
    if len(inputs) < 2 or spm_unit.count == 1:
        return status
    # Core carries the latest array. A later answer from another family
    # can replace this family's entry with the default in that array.
    status = status.copy()
    for when in sorted(inputs, key=lambda p: p.start):
        if when.start > period.start:
            break
        own = reported(spm_unit, name, when)
        status[own] = spm_unit(name, when)[own]
    return status


class DCTANFWorkSanction(Enum):
    UNKNOWN = "Not entered"
    NONE = "No work sanction this month"
    IMPOSED = "A work sanction is in effect this month"


class dc_tanf_work_sanction(Variable):
    value_type = Enum
    possible_values = DCTANFWorkSanction
    default_value = DCTANFWorkSanction.UNKNOWN
    entity = SPMUnit
    label = "DC TANF work sanction status"
    definition_period = MONTH
    defined_for = StateCode.DC
    documentation = (
        "Supply whether D.C. has a work sanction in effect on the family's TANF "
        "for the month. Job search, training and community service count as work "
        "activities too, so paid hours alone don't show a sanction. When the "
        "status is unknown, the model takes an enrolled family that doesn't meet "
        "its test of paid hours as sanctioned."
    )
    reference = (
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19d#(c)",
        "https://code.dccouncil.gov/us/dc/council/code/sections/4-205.19f#(g)",
    )
