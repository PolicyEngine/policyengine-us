from policyengine_us.model_api import *


class fcc_fpg_ratio(Variable):
    value_type = float
    entity = SPMUnit
    label = "Federal poverty ratio per FCC"
    documentation = (
        "SPM unit's ratio of IRS gross income to their federal poverty guideline"
    )
    definition_period = YEAR
    reference = "https://www.govinfo.gov/content/pkg/CFR-2022-title47-vol3/pdf/CFR-2022-title47-vol3-sec54-400.pdf"
    unit = "/1"

    def formula(spm_unit, period, parameters):
        income = add(spm_unit, period, ["irs_gross_income"])
        fpg = spm_unit("spm_unit_fpg", period)
        return income / fpg
