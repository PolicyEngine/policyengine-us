from policyengine_us.model_api import *
from policyengine_us.variables.gov.usda.snap.income.gross.snap_gross_income_helpers import (
    gross_test_income,
    gross_test_share,
)


class snap_gross_test_income(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    label = "SNAP gross income for the gross income test"
    documentation = (
        "Gross income compared with the gross income limits: income as the "
        "state rounds it, or actual income if that is lower. "
        "Income entered directly is tested as entered."
    )
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2014/#c",
        "https://www.ecfr.gov/current/title-7/section-273.11#p-273.11(c)(3)(i)",
        "https://www.ecfr.gov/current/title-7/section-273.10#p-273.10(e)(1)(ii)",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        share = gross_test_share(spm_unit.members, period)
        return gross_test_income(spm_unit, period, parameters, share)
