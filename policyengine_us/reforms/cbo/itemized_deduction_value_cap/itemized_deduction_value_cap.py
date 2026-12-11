from policyengine_us.model_api import *

CBO_OPTION_40 = (
    "https://www.cbo.gov/system/files/2026-12/62259-budget-options.pdf#page=58"
)

# The regular tax before credits, without this reform's tax or the AMT.
REGULAR_TAX = ["income_tax_main_rates", "capital_gains_tax"]


def create_itemized_deduction_value_cap() -> Reform:
    class itemized_deduction_value_cap_tax(Variable):
        value_type = float
        entity = TaxUnit
        label = "CBO itemized deduction value cap tax"
        documentation = (
            "The reduction in regular income tax from itemized deductions in "
            "excess of the capped share of their total value, added to the "
            "regular tax under the Congressional Budget Office's option to "
            "limit the tax benefit of itemized deductions."
        )
        unit = USD
        definition_period = YEAR
        reference = CBO_OPTION_40

        def formula(tax_unit, period, parameters):
            p = parameters(period).gov.contrib.cbo.itemized_deduction_value_cap
            if not p.in_effect:
                return np.zeros(tax_unit.count)
            itemizes = tax_unit("tax_unit_itemizes", period)
            if not itemizes.any():
                return np.zeros(tax_unit.count)
            # CBO Option 40, alternative 3 (Options for Reducing the Deficit:
            # 2027 to 2036, printed page 52, PDF page 58) limits "the tax
            # benefit of itemized deductions (the reduction in tax liabilities
            # from those deductions) to 22 percent of their total value." It
            # is read three ways:
            # 1. The total value is the itemized deductions before the section
            #    68 reduction. The page describes that limitation as current
            #    law and the option does not repeal it, so taxable income
            #    still uses the reduced deductions.
            # 2. The reduction in tax is measured against no itemized
            #    deductions, not against the standard deduction. The branch
            #    keeps every unit itemizing with zero itemized deductions,
            #    before and after the section 68 reduction, so the qualified
            #    business income deduction (whose taxable income limit uses
            #    the deductions before that reduction) and capital gains
            #    stacking recompute on the higher taxable income.
            # 3. This tax is regular tax: the reform adds it to
            #    regular_tax_before_credits, so the AMT comparison counts it
            #    and the AMT shrinks by it when the AMT binds.
            tax_with_itemized = add(tax_unit, period, REGULAR_TAX)
            branch = get_override_branch(
                tax_unit.simulation,
                "itemized_deduction_value_cap",
                period,
                {
                    "tax_unit_itemizes": np.ones(tax_unit.count, dtype=bool),
                    "total_itemized_taxable_income_deductions": np.zeros(
                        tax_unit.count
                    ),
                    "itemized_taxable_income_deductions": np.zeros(tax_unit.count),
                },
            )
            tax_without_itemized = sum(
                branch.calculate(variable, period) for variable in REGULAR_TAX
            )
            tax_benefit = tax_without_itemized - tax_with_itemized
            total_value = tax_unit("total_itemized_taxable_income_deductions", period)
            excess_benefit = max_(0, tax_benefit - p.rate * total_value)
            return where(itemizes, excess_benefit, 0)

    class income_tax_before_credits(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "income tax before credits"
        unit = USD
        documentation = "Total (regular + AMT) income tax liability before credits"

        adds = [
            "income_tax_main_rates",
            "capital_gains_tax",
            "alternative_minimum_tax",
            "itemized_deduction_value_cap_tax",
        ]

    class regular_tax_before_credits(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "Regular tax before credits"
        documentation = (
            "The regular tax on all taxable income, qualified dividends and "
            "capital gains included, before credits: the tax at the main rates "
            "plus the capital gains tax, which income_tax_before_credits also "
            "adds. Schedule D Tax Worksheet line 47 (or Qualified Dividends and "
            "Capital Gain Tax Worksheet line 25, or the Tax Table or Tax "
            "Computation Worksheet without dividends or gains); for a Form 2555 "
            "filer, line 6 of the Foreign Earned Income Tax Worksheet. Form 6251 "
            "line 10 starts from it."
        )
        unit = USD
        reference = [
            dict(
                title="26 U.S. Code § 1(h)(1)",
                href="https://www.law.cornell.edu/uscode/text/26/1#h_1",
            ),
            dict(
                title="2025 Instructions for Schedule D (Form 1040), Schedule D Tax Worksheet, line 47",
                href="https://www.irs.gov/pub/irs-prior/i1040sd--2025.pdf#page=16",
            ),
            dict(
                title="2025 Form 6251, line 10",
                href="https://www.irs.gov/pub/irs-prior/f6251--2025.pdf#page=1",
            ),
        ]
        adds = [
            "income_tax_main_rates",
            "capital_gains_tax",
            "itemized_deduction_value_cap_tax",
        ]

    class reform(Reform):
        def apply(self):
            self.update_variable(itemized_deduction_value_cap_tax)
            self.update_variable(income_tax_before_credits)
            self.update_variable(regular_tax_before_credits)

    return reform


def create_itemized_deduction_value_cap_reform(
    parameters, period, bypass: bool = False
):
    if bypass or reform_is_active(
        parameters, period, "gov.contrib.cbo.itemized_deduction_value_cap.in_effect"
    ):
        return create_itemized_deduction_value_cap()
    return None


itemized_deduction_value_cap = create_itemized_deduction_value_cap_reform(
    None, None, bypass=True
)
