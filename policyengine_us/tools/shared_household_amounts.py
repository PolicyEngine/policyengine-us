import numpy as np


def share_positive_household_amount(spm_unit, amount):
    """Split a household amount projected onto SPM units equally, flooring it at zero."""
    # Each unit contributes one in total, regardless of its number of members.
    nb_persons = spm_unit.nb_persons()
    person_unit_weight = spm_unit.project(
        np.where(nb_persons > 0, 1.0 / np.maximum(nb_persons, 1), 0.0)
    )
    units_per_household = np.round(spm_unit.members.household.sum(person_unit_weight))
    units_for_spm_unit = np.maximum(spm_unit.max(units_per_household), 1.0).astype(
        np.float64
    )
    return np.maximum(amount, 0.0) / units_for_spm_unit
