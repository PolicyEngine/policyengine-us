from policyengine_us.model_api import *


class nm_medical_care_expense_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Mexico medical care expense deduction"
    unit = USD
    definition_period = YEAR
    reference = (
        # 7-2-35. DEDUCTION – UNREIMBURSED OR UNCOMPENSATED MEDICAL CARE EXPENSES
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf#page=249",
        # 7-2-37(B), the rates, and (C)(4)(d), insurance
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/856ebf4b-3814-49dd-8631-ebe579d6a42b/Personal%20Income%20Tax.pdf#page=252",
        # Tax Form Instructions Page PIT-1-26 LINE 16. Medical Care Expense Deduction
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/1afc56af-ea90-4d48-82e5-1f9aeb43255a/PITbook2022.pdf#page=31",
        # 2023 PIT-1 instructions, line 16.
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/90560f4e-0ef0-4e52-a003-878b84f858bb/PITbook2023.pdf#page=33",
        # 7-2-37. Deduction; unreimbursed or uncompensated medical care expenses.
        "https://nmonesource.com/nmos/nmsa/en/item/4340/index.do#!fragment/zoupio-_Toc140503888/BQCwhgziBcwMYgK4DsDWszIQewE4BUBTADwBdoAvbRABwEtsBaAfX2zgEYAWABgFYeAZgAcogJQAaZNlKEIARUSFcAT2gBydRIiEwuBIuVrN23fpABlPKQBCagEoBRADKOAagEEAcgGFHE0jAAI2hSdjExIA",
    )
    defined_for = StateCode.NM

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.nm.tax.income.deductions.medical_care_expense
        # the deduction amount is based on filing status, agi, and eligible expenses.
        filing_status = tax_unit("filing_status", period)
        statuses = filing_status.possible_values
        agi = tax_unit("adjusted_gross_income", period)
        # PIT-1 line 16: "you may claim only unreimbursed and uncompensated
        # medical expenses not included in your itemized deduction amount on
        # federal Schedule A". An itemizer loses what the federal deduction
        # took, the expenses above the federal floor.
        federal_deduction = tax_unit("tax_unit_itemizes", period) * tax_unit(
            "medical_expense_deduction", period
        )
        # A supplied federal deduction can exceed the expenses on record.
        expenses = max_(
            0, tax_unit("itemized_medical_expenses", period) - federal_deduction
        )
        # At an AGI of zero or less, count only the filers' own care. Insurance
        # counts "if the insurance or other amount is paid from income included
        # in the taxpayer's adjusted gross income" (7-2-37(C)(4)(d)), and the
        # input does not say who paid for a dependent's care.
        own_care = tax_unit_non_dep_sum("other_medical_expenses", tax_unit, period)
        expenses = where(agi > 0, expenses, min_(expenses, own_care))
        # The first rate is for an AGI "not over" its limit, so also for zero
        # and a loss. The brackets start over 0, so look those up at $1.
        rate_agi = max_(agi, 1)
        # Use `right=True` to reflect "over ... but not over ...".
        rate = select(
            [
                filing_status == statuses.SINGLE,
                filing_status == statuses.JOINT,
                filing_status == statuses.HEAD_OF_HOUSEHOLD,
                filing_status == statuses.SEPARATE,
                filing_status == statuses.SURVIVING_SPOUSE,
            ],
            [
                p.single.calc(rate_agi, right=True),
                p.joint.calc(rate_agi, right=True),
                p.head_of_household.calc(rate_agi, right=True),
                p.separate.calc(rate_agi, right=True),
                p.surviving_spouse.calc(rate_agi, right=True),
            ],
        )
        return expenses * rate
