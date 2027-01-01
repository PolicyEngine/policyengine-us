from policyengine_core.holders.holder import boolean_from_text
from policyengine_core.periods import period as parse_period
from policyengine_us.model_api import *
from policyengine_us.tools.section_911 import section_911_gross_exclusion
from policyengine_us.variables.gov.aca.individual_shared_responsibility.individual_shared_responsibility_household_income import (
    cents,
    claimed_dependent_elsewhere,
    entered_2014,
    gross_capital_gains,
    gross_income_2014,
    input_rows,
)


def coverage_gaps(person, period, months):
    name = "lacks_required_health_coverage"
    gaps = [person(name, month) for month in months]
    # Core dispatches an annual stock across the whole array. If another
    # person entered January alone, that can also fill their later months.
    rows = input_rows(person)
    if not rows:
        return gaps
    # A multi-month input can also be stored as one span without filling
    # individual months. Read those spans without changing the shared arrays.
    gaps = [gap.copy() for gap in gaps]
    for i, key in enumerate(person.ids):
        row = rows.get(key, {}).get(name)
        if isinstance(row, dict):
            spans = []
            for start, value in row.items():
                if isinstance(value, (str, bytes)):
                    value = boolean_from_text(value)
                if value is not None:
                    spans.append((parse_period(start), value))
            # The shortest entries covering each month decide, with any true entry breaking a tie.
            for month, gap in zip(months, gaps):
                covering = [
                    (span.size_in_days, value)
                    for span, value in spans
                    if span.contains(month)
                ]
                shortest = min((days for days, _ in covering), default=None)
                gap[i] = any(value for days, value in covering if days == shortest)
    return gaps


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
        "https://www.irs.gov/pub/irs-prior/i8965--2014.pdf#page=6",
    )

    def formula_2014_01_01(tax_unit, period, parameters):
        p = parameters(period).gov.aca.individual_shared_responsibility
        amount = p.applicable_dollar_amount
        if amount == 0 and p.income_rate == 0:
            return 0

        person = tax_unit.members
        months = period.get_subperiods(MONTH)
        gaps = coverage_gaps(person, period, months)
        if not any(gap.any() for gap in gaps):
            return 0

        claimed_elsewhere = (
            (
                person("is_tax_unit_head", period)
                & person.tax_unit("head_is_dependent_elsewhere", period)
            )
            | (
                person("is_tax_unit_spouse", period)
                & person.tax_unit("spouse_is_dependent_elsewhere", period)
            )
            | claimed_dependent_elsewhere(person, period)
        )
        income = (
            cents(tax_unit("individual_shared_responsibility_household_income", period))
            / 100
        )
        threshold = tax_unit(
            "individual_shared_responsibility_filing_threshold", period
        )
        percentage = p.income_rate * max_(income - threshold, 0)
        total = 0
        cap = 0
        monthly_premium = round(p.bronze_premium * 100)
        for month, gap in zip(months, gaps):
            liable = gap & ~claimed_elsewhere
            if not liable.any():
                continue
            count = tax_unit.sum(liable)
            child = person("age_in_month", month) < p.child_age_limit
            units = tax_unit.sum(liable * where(child, p.child_rate, 1))
            flat = amount * min_(units, p.family_cap_multiple)
            total = total + where(count > 0, max_(flat, percentage), 0)
            cap = cap + monthly_premium * min_(count, p.bronze_family_size_limit)

        # Section 5000A(e)(2) tests household income. Notice 2014-76
        # also exempts the household based on the filers' gross income.
        if period.start.year == 2014:
            filer = ~person("is_tax_unit_dependent", period)
            # Form 8965, p. 6 counts gains before losses for this exemption.
            # Household income above still uses the net gain.
            gross = gross_income_2014(person, period, parameters)
            netted = max_(0, cents(person("capital_gains", period)))
            gross = gross + cents(gross_capital_gains(person, period)) - netted
            gross = filer * cents(
                entered_2014(person, period, "irs_gross_income", gross / 100)
            )
        else:
            gross = cents(person("irs_gross_income", period))
        gross_income = (
            tax_unit.sum(gross) + cents(section_911_gross_exclusion(tax_unit, period))
        ) / 100
        exempt = (
            (income < threshold)
            | (gross_income < threshold)
            | (income == 0)
            | (gross_income == 0)
        )
        return where(exempt, 0, min_(total / len(months), cap / 100))
