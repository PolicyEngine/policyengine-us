from policyengine_us.model_api import *
from policyengine_us.tools.section_911 import section_911_gross_exclusion


class individual_shared_responsibility_payment(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    unit = USD
    label = "Individual shared responsibility payment"
    documentation = "Section 5000A(b)-(e) charges the greater amount each liable month, subject to an annual bronze premium cap."
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2016-title26/html/USCODE-2016-title26-subtitleD-chap48-sec5000A.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2023-title26/html/USCODE-2023-title26-subtitleD-chap48-sec5000A.htm",
        "https://www.govinfo.gov/content/pkg/USCODE-2018-title26/html/USCODE-2018-title26-subtitleF-chap61-subchapA-partII-subpartB-sec6012.htm",
        "https://www.irs.gov/pub/irs-prior/i8965--2018.pdf#page=7",
        "https://www.irs.gov/pub/irs-prior/i8965--2018.pdf#page=16",
        "https://www.irs.gov/pub/irs-drop/n-14-76.pdf#page=3",
    )

    def formula_2015_01_01(tax_unit, period, parameters):
        p = parameters(period).gov.aca.individual_shared_responsibility
        amount = p.applicable_dollar_amount
        if amount == 0 and p.income_rate == 0:
            return 0

        person = tax_unit.members
        months = period.get_subperiods(MONTH)
        gaps = [person("lacks_required_health_coverage", month) for month in months]
        if not any(gap.any() for gap in gaps):
            return 0

        claimed_elsewhere = (
            person("is_tax_unit_head", period)
            & person.tax_unit("head_is_dependent_elsewhere", period)
        ) | (
            person("is_tax_unit_spouse", period)
            & person.tax_unit("spouse_is_dependent_elsewhere", period)
        )
        income = tax_unit("individual_shared_responsibility_household_income", period)
        threshold = tax_unit(
            "individual_shared_responsibility_filing_threshold", period
        )
        percentage = p.income_rate * max_(income - threshold, 0)
        total = 0
        cap = 0
        for month, gap in zip(months, gaps):
            liable = gap & ~claimed_elsewhere
            if not liable.any():
                continue
            count = tax_unit.sum(liable)
            child = person("age_in_month", month) < p.child_age_limit
            units = tax_unit.sum(liable * where(child, p.child_rate, 1))
            flat = amount * min_(units, p.family_cap_multiple)
            total = total + where(count > 0, max_(flat, percentage), 0)
            cap = cap + p.bronze_premium * min_(count, p.bronze_family_size_limit)

        # Section 5000A(e)(2) tests household income. Notice 2014-76
        # also exempts the household based on the filers' gross income.
        gross_income = add(tax_unit, period, ["irs_gross_income"]) + (
            section_911_gross_exclusion(tax_unit, period)
        )
        exempt = (
            (np.round(income.astype(np.float64) - threshold, 2) < 0)
            | (np.round(gross_income.astype(np.float64) - threshold, 2) < 0)
            | (income == 0)
            | (gross_income == 0)
        )
        return where(exempt, 0, min_(total / len(months), cap))
