from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.tax.income.non_refundable_credit_cap import (
    applied_state_non_refundable_credit,
)


class wi_property_tax_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin property tax credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revenue.wi.gov/TaxForms2021/2021-Form1f.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2021/2021-Form1-Inst.pdf#page=17",
        "https://www.revenue.wi.gov/TaxForms2022/2022-Form1f.pdf#page=2",
        "https://www.revenue.wi.gov/TaxForms2022/2022-Form1-Inst.pdf#page=17",
        "https://docs.legis.wisconsin.gov/misc/lfb/informational_papers/january_2023/0002_individual_income_tax_informational_paper_2.pdf#page=19",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/54m/d",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        ordered_credits = parameters(
            period
        ).gov.states.wi.tax.income.credits.non_refundable
        return applied_state_non_refundable_credit(
            tax_unit,
            period,
            ordered_credits,
            "wi_income_tax_before_credits",
            "wi_property_tax_credit",
            "wi_property_tax_credit_potential",
        )

    def formula_2025_01_01(tax_unit, period, parameters):
        # The optimizer reads this credit to compare against the standard return.
        # The verified actual claim can bar School without reading that comparison.
        actual_retirement_claim = tax_unit(
            "wi_veterans_property_tax_credit_retirement_income_exclusion_claimed",
            period,
        )
        standard_credit = wi_property_tax_credit.formula(tax_unit, period, parameters)
        return where(actual_retirement_claim, 0, standard_credit)
