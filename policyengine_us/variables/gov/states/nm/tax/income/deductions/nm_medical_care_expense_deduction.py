from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.nm.tax.income._filers import (
    filers_marked_as_dependents,
    premiums_of_marked_filers,
)
from policyengine_us.variables.gov.states.nm.tax.income._separate_returns import (
    _supplied_returns,
)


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
        # 2024 PIT-1 instructions, line 16: expenses paid "for you, your
        # spouse, or a dependent".
        "https://klvg4oyd4j.execute-api.us-west-2.amazonaws.com/prod/PublicFiles/34821a9573ca43e7b06dfad20f5183fd/97f27f33-5e23-4a25-ad68-0980a22b802d/PITbook2024.pdf#page=33",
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
        medical_expenses = tax_unit("itemized_medical_expenses", period)
        expenses = max_(0, medical_expenses - federal_deduction)
        # The federal amount leaves out the premiums of filers whom the model
        # marks as dependents, such as a spouse under 18. The deduction is for
        # what the filers pay "for you, your spouse, or a dependent" (PIT-1
        # line 16). A supplied federal amount is used as given.
        if not has_input_for_period(
            tax_unit.simulation, "itemized_medical_expenses", period
        ):
            marked_premiums = premiums_of_marked_filers(tax_unit, period, parameters)
            medical_expenses = medical_expenses + marked_premiums
            expenses = expenses + marked_premiums
        # Some care doesn't count here, such as cosmetic surgery or a visit to
        # a physician without a New Mexico license (7-2-37(C)(4) and (5)). An
        # entry comes off that person's own care, never below zero.
        person = tax_unit.members
        care = person("other_medical_expenses", period)
        not_counted = min_(
            max_(person("nm_medical_expenses_not_counted", period), 0), max_(care, 0)
        )
        # No source says which expenses the federal deduction took first, so
        # it counts as taking the care that New Mexico leaves out first.
        counted = max_(0, medical_expenses - tax_unit.sum(not_counted))
        # At an AGI of zero or less, start with the filers' own care. Insurance
        # counts "if the insurance or other amount is paid from income included
        # in the taxpayer's adjusted gross income" (7-2-37(C)(4)(d)). Filers whom the
        # model marks as dependents count too, unless the model's AGI leaves
        # out income of theirs.
        marked, _ = filers_marked_as_dependents(tax_unit, period, parameters)
        if not has_input_for_period(
            tax_unit.simulation, "adjusted_gross_income", period
        ):
            marked = marked & (person("dependent_gross_income", period) == 0)
        filer = ~person("is_tax_unit_dependent", period) | marked
        own_care = tax_unit.sum(filer * (care - not_counted))
        payer = "tax_unit_dependent_paid_other_medical_expenses"
        noninsurance = own_care
        if has_input_for_period(tax_unit.simulation, payer, period):
            # An entered zero is read as care that the filers paid. Keep the own-care
            # ceiling on returns with no payer information. The federal
            # subtotal is already net of dependent payments, so apply this
            # as a separate ceiling, never a subtraction from that subtotal.
            # A dependent can have paid for care that doesn't count here, so
            # the ceiling never falls below the filers' own care.
            supplied = _supplied_returns(tax_unit, period, payer)
            paid = max_(tax_unit(payer, period), 0)
            eligible_care = tax_unit.sum(max_(care - not_counted, 0))
            noninsurance = where(
                supplied, max_(eligible_care - paid, own_care), own_care
            )
        expenses = min_(expenses, where(agi > 0, counted, noninsurance))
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
