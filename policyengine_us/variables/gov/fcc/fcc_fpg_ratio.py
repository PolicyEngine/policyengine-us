from policyengine_us.model_api import *


class fcc_fpg_ratio(Variable):
    value_type = float
    entity = SPMUnit
    label = "Federal poverty ratio per FCC"
    documentation = (
        "SPM unit's ratio of IRS gross income to their federal poverty guideline"
    )
    definition_period = YEAR
    reference = "https://www.law.cornell.edu/cfr/text/47/54.400#f"
    unit = "/1"

    def formula(spm_unit, period, parameters):
        # Rounded to the cent: a stored total can be a fraction of a cent off,
        # which would move a ratio that is exactly at the income limit.
        income = np.round(add(spm_unit, period, ["irs_gross_income"]), 2)
        fpg = spm_unit("spm_unit_fpg", period)
        return income / fpg
