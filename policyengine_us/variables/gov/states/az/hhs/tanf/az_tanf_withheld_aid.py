from policyengine_us.model_api import *
from policyengine_us.tools.general import has_input_for_period
from policyengine_us.variables.gov.hhs.tanf.cash._payment_decides import (
    _payment_decides,
)


class az_tanf_withheld_aid(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Arizona cash assistance too small to be paid"
    documentation = (
        "Whether the family takes up cash assistance and in a month of the year "
        "qualifies for a grant below the minimum, which isn't paid. Arizona "
        'says that "the assistance unit remains eligible for CA for all other '
        'purposes". Programs read this next to tanf, which counts paid grants only.'
    )
    definition_period = YEAR
    defined_for = StateCode.AZ
    reference = (
        "https://www.law.cornell.edu/regulations/arizona/Ariz-Admin-Code-SS-R6-12-705"
    )

    def formula(spm_unit, period, parameters):
        withheld = spm_unit.filled_array(False, dtype=bool)
        names = {"tanf", "tanf_if_takes_up"}
        if _payment_decides(spm_unit, period, names, parameters, {"az_tanf"}):
            return withheld
        for month in period.get_subperiods(MONTH):
            # A family's entry for a month stores zero for all the others.
            if has_input_for_period(spm_unit.simulation, "az_tanf", month):
                continue
            p = parameters(month).gov.states.az.hhs.tanf
            # The minimum starts in July 2010.
            if getattr(p, "minimum_payment", 0) > 0:
                withheld = withheld | (
                    spm_unit("az_tanf_eligible", month)
                    & (spm_unit("az_tanf", month) == 0)
                )
        return withheld & spm_unit("takes_up_tanf_if_eligible", period)
