from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dhss.tanf.eligibility.de_tanf_is_assistance_unit_member import (
    entered_or_calculated,
    unit_places,
)


def has_open_place(spm_unit, period, parameters):
    """Whether a place in the unit is open when nobody enters it."""
    # The first modeled grant is for October 2011.
    if period.start < (2011, 10, 1):
        return np.zeros(spm_unit.count, dtype=bool)
    _, is_open, _, _ = unit_places(spm_unit.members, period, parameters)
    return spm_unit.any(is_open)


def is_unsettled(person, period, parameters):
    spm_unit = person.spm_unit.reference_entity
    return spm_unit.project(
        entered_or_calculated(
            spm_unit,
            "de_tanf_unit_is_unsettled",
            period,
            parameters,
            has_open_place,
        )
    )


class de_tanf_unit_is_unsettled(Variable):
    value_type = int
    entity = SPMUnit
    label = "Entries leave a place in the Delaware TANF assistance unit open"
    documentation = (
        "1 when the entries don't show whether somebody belongs to the unit, and "
        "otherwise 0. The default, -1, means that nobody entered it, and then the "
        "model works it out, also when another family in the run has an entry. "
        "With two or more adults in the home, each one needs an entry that shows "
        "a parent: an own_children_in_household, or a parent_1_id or parent_2_id "
        "of a child that names the adult. A spouse less than 12 years older or "
        "younger needs none, and neither does a woman whose baby is due. For a "
        "grown child, enter the same kinds of entry for the parent. When the only "
        "child gets SSI, a second adult leaves a place open unless both parent "
        "ids identify just one unmarried parent at home. Beside a parent on "
        "SSI, when both parents of each child are identified, an unmarried "
        "partner who parents only a grown child is outside the unit unless "
        "their baby is due. An open place can make excluded people count, "
        "except a child on SSI when another child is in the unit. While a "
        "place is open, a month of low earnings doesn't restart the four "
        "months of the earnings disregard, and a grant below $10 for the "
        "whole family doesn't count for Head Start. To settle an open place, "
        "enter de_tanf_is_assistance_unit_member for everybody in the family "
        "and enter 0 or false here."
    )
    definition_period = MONTH
    default_value = -1
    defined_for = StateCode.DE
    # DSSM 3028.1 and 3028.2
    reference = (
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=38",
        "https://archive.regulations.delaware.gov/AdminCode/title16/Department%20of%20Health%20and%20Social%20Services/Division%20of%20Social%20Services/Delaware%20Social%20Services%20Manual/3000.pdf#page=39",
    )

    def formula(spm_unit, period, parameters):
        return has_open_place(spm_unit, period, parameters)
