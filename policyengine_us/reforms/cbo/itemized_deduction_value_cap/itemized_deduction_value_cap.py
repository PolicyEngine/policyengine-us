from policyengine_us.model_api import *

CBO_OPTION_40 = (
    "https://www.cbo.gov/system/files/2026-12/62259-budget-options.pdf#page=58"
)

# The tax liability the benefit is measured on, without this reform's tax:
# regular tax plus the AMT, before credits and surtaxes.
TAX_BEFORE_ADD_ON = ["regular_tax_before_credits", "alternative_minimum_tax"]


def create_itemized_deduction_value_cap() -> Reform:
    class itemized_deduction_value_cap_tax(Variable):
        value_type = float
        entity = TaxUnit
        label = "CBO itemized deduction value cap tax"
        documentation = (
            "The reduction in regular tax plus the alternative minimum tax "
            "from itemized deductions in excess of the capped share of their "
            "total value, added after the alternative minimum tax under the "
            "Congressional Budget Office's option to limit the tax benefit of "
            "itemized deductions."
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
            #    stacking recompute on the higher taxable income. With no
            #    itemized deductions there is nothing for the AMT to add
            #    back, so the branch adds back none.
            # 3. The tax liability is regular tax plus the AMT, so the benefit
            #    is measured on both and the cap reaches itemizers whose AMT
            #    binds. The add-on is added after the AMT, in
            #    income_tax_before_surtax: the AMT compares its tentative
            #    minimum tax with the regular tax alone and is not reduced by
            #    the add-on.
            tax_with_itemized = add(tax_unit, period, TAX_BEFORE_ADD_ON)
            branch = get_override_branch(
                tax_unit.simulation,
                "itemized_deduction_value_cap",
                period,
                {
                    "tax_unit_itemizes": np.ones(tax_unit.count, dtype=bool),
                    "itemized_taxable_income_deductions": np.zeros(tax_unit.count),
                    "total_itemized_taxable_income_deductions": np.zeros(
                        tax_unit.count
                    ),
                    "itemized_taxable_income_deductions_reduction": np.zeros(
                        tax_unit.count
                    ),
                    "amt_excluded_deductions": np.zeros(tax_unit.count),
                },
            )
            tax_without_itemized = sum(
                branch.calculate(variable, period) for variable in TAX_BEFORE_ADD_ON
            )
            tax_benefit = tax_without_itemized - tax_with_itemized
            total_value = tax_unit("total_itemized_taxable_income_deductions", period)
            excess_benefit = max_(0, tax_benefit - p.rate * total_value)
            return where(itemizes, excess_benefit, 0)

    class income_tax_before_surtax(Variable):
        value_type = float
        entity = TaxUnit
        definition_period = YEAR
        label = "Income tax before credits and surtaxes"
        unit = USD
        documentation = (
            "Regular tax plus the alternative minimum tax, before credits, "
            "plus the CBO itemized deduction value cap tax, added after the "
            "AMT. Reforms that add a surtax on top read it."
        )

        adds = [
            "regular_tax_before_credits",
            "alternative_minimum_tax",
            "itemized_deduction_value_cap_tax",
        ]

    class reform(Reform):
        def apply(self):
            self.update_variable(itemized_deduction_value_cap_tax)
            self.update_variable(income_tax_before_surtax)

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
