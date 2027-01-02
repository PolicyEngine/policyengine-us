from policyengine_us.model_api import *
from policyengine_us.tools.parameters import FIRST_MODELED_YEAR
from policyengine_us.variables.gov.usda.snap.income.deductions.shelter.snap_energy_assistance_helpers import (
    own_entries,
)


def newest_own_answer(spm_unit, name, years, otherwise):
    """Each household's own newest answer in these years, oldest year first.

    Once one household enters an answer, Core stores a no for every household that
    leaves it out. So the entries decide whose answer counts, and a household
    without one gets the value in otherwise.
    """
    result = own_entries(spm_unit, name, years, with_overrides=True)
    if result is None:
        # No household's entry to tell apart, as with a data file.
        return spm_unit(name, years[-1])
    answer = otherwise
    for year, entries in zip(years, zip(*result[0])):
        answered = np.array([entry is not None for entry in entries])
        if answered.any():
            answer = where(answered, spm_unit(name, year), answer)
    return answer


class snap_has_qualifying_phone_expense(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Has phone costs that qualify for a SNAP utility allowance"
    definition_period = YEAR
    reference = (
        "https://oig.wv.gov/media/5446/download?inline=#page=12",
        "https://oig.wv.gov/media/39420/download?inline=#page=7",
    )

    def formula(spm_unit, period, parameters):
        west_virginia = spm_unit.household("state_code", period) == StateCode.WV
        # An entered no for this year goes before an amount from an earlier year.
        billed = add(spm_unit, period, ["phone_expense"]) > 0
        has_phone = newest_own_answer(spm_unit, "has_phone_expense", [period], billed)
        # An answer on prepaid service holds until the household gives another one.
        past_years = max(period.start.year - FIRST_MODELED_YEAR, 0)
        prepaid_only = newest_own_answer(
            spm_unit,
            "phone_expense_is_prepaid_only",
            [period.offset(-n) for n in range(past_years, -1, -1)],
            np.zeros(spm_unit.count, dtype=bool),
        )
        return has_phone & ~(west_virginia & prepaid_only)
