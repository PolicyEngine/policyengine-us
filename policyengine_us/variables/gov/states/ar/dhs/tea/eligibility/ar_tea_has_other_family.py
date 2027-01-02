from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ar.dhs.tea._ar_tea_family import (
    has_two_families,
)


class ar_tea_has_other_family(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Two Arkansas TEA families live in this SPM unit"
    documentation = (
        "Enter true for the year if two separate TEA families share the home. "
        "For two steady grants, enter their combined annual cash aid as tanf "
        "so SNAP counts both. The model calculates only one grant. "
        "Without an entry, two eligible children can show separate families: "
        "their ids name other parents, or their parents in the home aren't the same. "
        "The state gives each family its own grant, and the model has one unit. So one "
        "family's income would end the other's grant. The rules that find a second "
        "parent, count support entered on a parent on SSI, or let SNAP follow the grant "
        "by person and month are off for such a home, in every month of the year."
    )
    definition_period = YEAR
    defined_for = StateCode.AR
    # 20 CAR § 502-402(f)(3), PDF pages 59-61.
    reference = "https://webftp.blr.arkansas.gov/Home/FTPDocument?path=CAR%2FParts%2F20CARpt502.pdf#page=59"

    def formula(spm_unit, period, parameters):
        two_families = np.zeros(spm_unit.count, dtype=bool)
        if not (spm_unit.household("state_code_str", period) == "AR").any():
            return two_families
        person = spm_unit.members
        for month in period.get_subperiods(MONTH):
            # The TEA rules that the model has start in July 1997.
            if month.start >= (1997, 7, 1):
                p = parameters(month).gov.states.ar.dhs.tea.eligibility
                two_families = two_families | spm_unit.any(
                    has_two_families(person, month, p)
                )
        return two_families
