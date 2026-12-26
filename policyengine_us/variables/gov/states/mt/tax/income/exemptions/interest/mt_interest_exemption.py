from policyengine_us.model_api import *


def mt_eligible_senior_interest(person, period):
    """Taxable interest eligible for Montana's senior interest exemption.

    Excludes direct U.S. government interest already exempt on Line 2
    (ARM 42.15.215), while honoring ``mt_us_govt_mutual_fund_dividends_person``
    for the portion of ``us_govt_interest_person`` attributable to non-qualified
    mutual fund dividends (capped at effective dividends less qualified
    dividends so legacy ``dividend_income``, aggregate ``ordinary_dividend_income``,
    and component inputs behave identically).
    """
    taxable_interest = max_(person("taxable_interest_income", period), 0)
    us_govt = max_(person("us_govt_interest_person", period), 0)
    non_qualified_dividends = max_(
        person("dividend_income", period)
        - max_(person("qualified_dividend_income", period), 0),
        0,
    )
    us_govt_dividends = min_(
        us_govt,
        min_(
            max_(person("mt_us_govt_mutual_fund_dividends_person", period), 0),
            non_qualified_dividends,
        ),
    )
    us_govt_from_interest = max_(us_govt - us_govt_dividends, 0)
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
