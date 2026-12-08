from policyengine_us.model_api import *


def wi_tax_from_taxable_income(taxable_income, filing_status, rates):
    statuses = filing_status.possible_values
    # Wis. Stat. 71.01(5m) includes qualifying surviving spouses in head of household.
    return select(
        [
            filing_status == statuses.SINGLE,
            filing_status == statuses.JOINT,
            filing_status == statuses.SEPARATE,
            (filing_status == statuses.HEAD_OF_HOUSEHOLD)
            | (filing_status == statuses.SURVIVING_SPOUSE),
        ],
        [
            rates.single.calc(taxable_income),
            rates.joint.calc(taxable_income),
            rates.separate.calc(taxable_income),
            rates.head_of_household.calc(taxable_income),
        ],
    )


class wi_income_tax_before_credits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Wisconsin income tax before credits"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/01/5m",
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/06",
        "https://www.revenue.wi.gov/TaxForms2021/2021-Form1f.pdf",
        "https://www.revenue.wi.gov/TaxForms2021/2021-Form1-Inst.pdf",
        "https://www.revenue.wi.gov/TaxForms2022/2022-Form1f.pdf",
        "https://www.revenue.wi.gov/TaxForms2022/2022-Form1-Inst.pdf",
        "https://docs.legis.wisconsin.gov/misc/lfb/informational_papers/january_2023/0002_individual_income_tax_informational_paper_2.pdf",
    )
    defined_for = StateCode.WI

    def formula(tax_unit, period, parameters):
        taxinc = tax_unit("wi_taxable_income", period)
        fstatus = tax_unit("filing_status", period)
        rates = parameters(period).gov.states.wi.tax.income.rates
        return wi_tax_from_taxable_income(taxinc, fstatus, rates)
