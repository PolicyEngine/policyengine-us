from policyengine_us.model_api import *


class mn_itemizing(Variable):
    value_type = bool
    entity = TaxUnit
    label = "whether or not itemizing Minnesota deductions"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_21_0.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_inst_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-12/m1_22.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2024-02/m1-inst-22.pdf",
        "https://www.revisor.mn.gov/statutes/cite/290.0132#stat.290.0132.19",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        std_ded = tax_unit("mn_standard_deduction", period)
        itm_ded = tax_unit("mn_itemized_deductions", period)
        return itm_ded > std_ded

    def formula_2021(tax_unit, period, parameters):
        standard = add(
            tax_unit,
            period,
            ["mn_standard_deduction", "mn_charity_subtraction_if_not_itemizing"],
        )
        return tax_unit("mn_itemized_deductions", period) > standard
