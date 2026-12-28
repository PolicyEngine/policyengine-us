from policyengine_us.model_api import *


class snap_unit_tanf_is_calculated(Variable):
    value_type = bool
    entity = SPMUnit
    definition_period = MONTH
    label = "Model calculates the TANF that SNAP counts for the unit"
    documentation = (
        "Whether the unit gets TANF and the model calculates the amount. It's false "
        "if tanf is entered with another amount than the one that the model "
        "calculates. An amount that is entered for a state's own program, such as "
        "ks_tanf, looks like a calculated one."
    )
    reference = "https://www.ecfr.gov/current/title-7/section-273.9#p-273.9(b)(2)(i)"

    def formula(spm_unit, period, parameters):
        year = period.this_year
        tanf = spm_unit("tanf", year)
        # An entry replaces tanf and leaves tanf_if_takes_up as it is. The cent
        # allows for rounding in 32-bit storage.
        differs = np.abs(tanf - spm_unit("tanf_if_takes_up", year)) > 0.01
        return (tanf > 0) & ~differs
