from policyengine_us.model_api import *


def mt_eligible_senior_interest(person, period):
    """Taxable interest eligible for Montana's senior interest exemption.

    Excludes U.S. government interest already exempt on Line 2 (ARM 42.15.215)
    without double-counting U.S. government mutual-fund dividends carried in
    ``us_govt_interest_person``.
    """
    taxable_interest = max_(person("taxable_interest_income", period), 0)
    us_govt = max_(person("us_govt_interest_person", period), 0)
    # Under IRC § 1(h)(11) / § 854(b), U.S. government mutual-fund distributions
    # are ordinary non-qualified dividends, never qualified stock dividends.
    non_qualified_dividends = max_(person("non_qualified_dividend_income", period), 0)
    us_govt_from_interest = max_(us_govt - non_qualified_dividends, 0)
    return max_(taxable_interest - us_govt_from_interest, 0)


class mt_interest_exemption(Variable):
    value_type = float
    entity = TaxUnit
    label = "Montana interest exemption for the tax unit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenuefiles.mt.gov/files/Forms/Montana-Individual-Income-Tax-Return-Form-2-Instructions/2022_Montana_Individual_Income_Tax_Return_Form_2_Instructions.pdf#page=25",
        "https://rules.mt.gov/gateway/RuleNo.asp?RN=42%2E15%2E215",
    )
    defined_for = StateCode.MT

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.mt.tax.income.exemptions

        if p.applies:
            filing_status = tax_unit("filing_status", period)
            cap = p.interest.cap[filing_status]
            person = tax_unit.members
            head_or_spouse = person("is_tax_unit_head_or_spouse", period)
            interest_income = (
                mt_eligible_senior_interest(person, period) * head_or_spouse
            )
            total_interest_income = tax_unit.sum(interest_income)
            return min_(cap, total_interest_income)

        return 0
