from policyengine_us.model_api import *


class mn_marriage_credit(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota marriage credit"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.0675",
        # Through 2018: subdivision 1(d), and 2018 Schedule M1MA, line 11
        "https://www.revisor.mn.gov/statutes/2018/cite/290.0675#stat.290.0675.1",
        "https://www.revenue.state.mn.us/sites/default/files/2018-11/m1ma_18.pdf#page=1",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1ma_21.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2023-01/m1ma_22.pdf",
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1ma-26.pdf#page=1",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        mn_itax = parameters(period).gov.states.mn.tax.income
        p = mn_itax.credits.marriage
        # determine filing status eligibility
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        # Determine the lesser-earning spouse's income.
        person = tax_unit.members
        income = person("mn_marriage_credit_earned_income", period)
        is_head = person("is_tax_unit_head", period)
        head_income = tax_unit.sum(is_head * income)
        is_spouse = person("is_tax_unit_spouse", period)
        spouse_income = tax_unit.sum(is_spouse * income)
        min_income = min_(head_income, spouse_income)
        taxinc0 = tax_unit("mn_taxable_income", period)
        # determine credit amount
        std_ded = mn_itax.deductions.standard.base[filing_status]
        fractional_std_ded = p.standard_deduction_fraction * std_ded
        # Through 2018 the amount for one exemption came off as well.
        exemption = mn_itax.exemptions.filers_included * mn_itax.exemptions.amount
        taxinc1 = max_(0, min_income - fractional_std_ded - exemption)
        itax1 = mn_itax.rates.single.calc(taxinc1)
        taxinc2 = max_(0, taxinc0 - taxinc1)
        itax2 = mn_itax.rates.single.calc(taxinc2)
        itax0 = tax_unit("mn_basic_tax", period)
        amount = max_(0, itax0 - itax1 - itax2)
        # Use the rounded Schedule M1MA maximum for years with a published value.
        maximum_amount = getattr(p, "maximum_amount", np.inf)
        # Candidate: us-mn:marriage-credit-income-minimums
        # Minn. Stat. § 290.0675, subds. 2–3, allows the tax difference to joint filers.
        return joint * min_(amount, maximum_amount)
