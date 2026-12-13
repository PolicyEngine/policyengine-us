from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.credits.earned_income.eitc_earned_income import (
    earned_income_before_medicaid_waiver_exclusion,
)


class actc_earned_income(Variable):
    value_type = float
    entity = TaxUnit
    label = "Earned income for the additional child tax credit"
    unit = USD
    documentation = (
        "Earned income on the Schedule 8812 Earned Income Worksheet (line "
        "7, carried to Schedule 8812 line 18a). It equals EITC earned income "
        "except for excluded Medicaid waiver payments, which each worksheet "
        "lets the filer include or leave out separately."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/24#d_1_B_i",
        "https://www.law.cornell.edu/uscode/text/26/32#c_2",
        "https://www.irs.gov/instructions/i1040s8",
    )

    def formula(tax_unit, period, parameters):
        # IRC 24(d)(1)(B)(i) uses earned income "within the meaning of
        # section 32", so this matches EITC earned income whenever both
        # worksheets leave out the same excluded Medicaid waiver payments,
        # including when there are none.
        eitc_earned_income = tax_unit("eitc_earned_income", period)
        eitc_excluded = tax_unit_non_dep_sum(
            "eitc_excluded_medicaid_waiver_payments", tax_unit, period
        )
        # Worksheet line 4 removes excluded Medicaid waiver payments unless
        # the person elects to include them, separately from the EIC
        # worksheet.
        actc_excluded = tax_unit_non_dep_sum(
            "actc_excluded_medicaid_waiver_payments", tax_unit, period
        )
        own_worksheet = max_(
            0,
            earned_income_before_medicaid_waiver_exclusion(tax_unit, period)
            - actc_excluded,
        )
        return where(actc_excluded == eitc_excluded, eitc_earned_income, own_worksheet)
