from policyengine_us.model_api import *
from policyengine_us.tools.schedule_a_line_5a import line_5a_sales_tax_elected


class ia_itemized_deductions_pre_limitation(Variable):
    value_type = float
    entity = TaxUnit
    label = "Iowa itemized deductions for tax unit before the high-income limitation"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/sites/default/files/2022-01/IA1040%2841-001%29.pdf",
        "https://revenue.iowa.gov/media/2650/download?inline",
        "https://revenue.iowa.gov/sites/default/files/2023-01/2022IA1040%2841001%29.pdf",
        "https://revenue.iowa.gov/media/2721/download?inline",
        "https://revenue.iowa.gov/taxes/tax-guidance/individual-income-tax/iowa-nonconformity-taxpayer-certainty-and-disaster-tax-relief-act-2019",
        # 2018 IA Schedule A, lines 1 to 25.
        "https://revenue.iowa.gov/media/2298/download?inline=#page=1",
        # 2018 IA 1040 expanded instructions, Schedule A line 4.
        "https://revenue.iowa.gov/media/2228/download?inline=#page=51",
        # 2022 IA Schedule A, line 4b.
        "https://revenue.iowa.gov/media/2679/download?inline=#page=1",
    )
    defined_for = StateCode.IA

    def formula(tax_unit, period, parameters):
        """
        FROM THE 2021 INSTRUCTIONS (PAGE 46):
          The $10,000 federal cap on the itemized deduction for state and
        local taxes does not apply for Iowa purposes. Taxpayers may still
        deduct eligible state and local taxes paid, independent of the
        federal dollar limitation.
        """
        # compute tax unit's itemized deductions
        p = parameters(period).gov.states.ia.tax.income.deductions.itemized
        if p.applies_federal:
            p_fed = parameters(period).gov.irs.deductions
            return add(tax_unit, period, p_fed.itemized_deductions)
        deductions = add(
            tax_unit,
            period,
            [
                "itemized_deductions_less_salt",
                "real_estate_taxes",
                # Schedule A line 6, from federal Schedule A line 5c.
                "personal_property_tax_deduction",
            ],
        )
        # Schedule A line 3 uses Iowa's own medical expense floor.
        deductions = (
            deductions
            + tax_unit("ia_medical_expense_deduction", period)
            - tax_unit("medical_expense_deduction", period)
        )
        if p.sales_tax_deducted:
            # Schedule A line 4b: general sales tax from federal Schedule A
            # line 5a, only for filers who itemized on the federal return and
            # deducted sales tax there. The 2018 through 2022 forms all have
            # this line.
            deducts_sales_tax = tax_unit(
                "tax_unit_itemizes", period
            ) & line_5a_sales_tax_elected(tax_unit, period)
            line_5a = tax_unit("state_and_local_sales_or_income_tax", period)
            deductions = deductions + where(deducts_sales_tax, max_(line_5a, 0), 0)
        # Iowa did not adopt the retroactive extension of the mortgage
        # insurance premium deduction for 2018 and 2019.
        if p.disallowed_interest_components:
            deductions = deductions - add(
                tax_unit, period, p.disallowed_interest_components
            )
        if p.misc_deduction_retained:
            # 2018: Iowa did not adopt the federal suspension of miscellaneous
            # deductions above 2% of federal AGI (Schedule A lines 19 to 24),
            # so they are added to the federal amounts, which leave them out.
            p_misc = parameters(period).gov.irs.deductions.itemized.misc
            expenses = tax_unit("total_misc_deductions", period)
            floor = p_misc.floor * tax_unit("positive_agi", period)
            deductions = deductions + max_(0, expenses - floor)
        return deductions
