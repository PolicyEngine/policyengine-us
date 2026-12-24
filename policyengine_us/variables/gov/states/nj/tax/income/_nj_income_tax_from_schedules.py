from policyengine_us.model_api import *


def nj_income_tax_from_schedules(taxable_income, filing_status, p):
    """New Jersey income tax on taxable income under N.J.S.A. 54A:2-1.

    ``p`` is the ``gov.states.nj.tax.income.main`` parameter node. Joint,
    head of household, and surviving spouse filers (subsection a) add the
    statutory base tax adjustment to the rate schedule's tax.
    """
    status = filing_status.possible_values
    # The statute's base tax applies to income "over $70,000 but not over
    # $80,000", so the adjustment is looked up with band tops (right=True).
    base_tax_adjustment = p.base_tax_adjustment.calc(taxable_income, right=True)
    return select(
        [
            filing_status == status.SINGLE,
            filing_status == status.JOINT,
            filing_status == status.HEAD_OF_HOUSEHOLD,
            filing_status == status.SURVIVING_SPOUSE,
            filing_status == status.SEPARATE,
        ],
        [
            p.single.calc(taxable_income),
            p.joint.calc(taxable_income) + base_tax_adjustment,
            p.head_of_household.calc(taxable_income) + base_tax_adjustment,
            p.surviving_spouse.calc(taxable_income) + base_tax_adjustment,
            p.separate.calc(taxable_income),
        ],
    )
