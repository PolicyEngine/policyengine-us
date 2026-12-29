from policyengine_us.model_api import *


def taxable_ss_magi_amount(tax_unit, period, parameters):
    irs = parameters(period).gov.irs
    gross_income_sources = irs.gross_income.sources
    ss_magi = irs.social_security.taxability.income
    # Total UI stands in for taxable UI. Reforms which drop the UI
    # variable from gross income drop it from SS-related MAGI too.
    income_sources_without_ss = [
        (
            "total_unemployment_compensation"
            if income_source == "taxable_unemployment_compensation"
            else income_source
        )
        for income_source in gross_income_sources
        if income_source != "taxable_social_security"
    ]
    income_sources_without_ss.append("tax_exempt_interest_income")
    gross_income = 0
    person = tax_unit.members
    not_dependent = ~person("is_tax_unit_dependent", period)
    for source in income_sources_without_ss:
        # Add positive values only - losses are deducted later.
        gross_income += not_dependent * max_(0, add(person, period, [source]))
    # IRC 86(b)(2) does not add back the section 131 exclusion for
    # qualified Medicaid waiver pay under IRS Notice 2014-7.
    if period.start.year >= 2014 and "irs_employment_income" in gross_income_sources:
        excluded = person("excluded_medicaid_waiver_payments", period)
        gross_income -= not_dependent * excluded
    gross_income = tax_unit.sum(gross_income)
    # IRC 86(b)(2)(A): determined without regard to section 911. Income
    # inputs are net of the section 911 amounts; add them back in full
    # (Form 2555 lines 45 and 50).
    gross_income += tax_unit("section_911_excluded_income", period)
    # Taxable basic income is in adjusted gross income, so it is in MAGI too.
    # Only the filers' share counts, as in adjusted_gross_income. A tax unit
    # dependent's basic income is on their own return.
    if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
        gross_income += add(tax_unit, period, ["filer_basic_income"])
    above_the_line_deductions = irs.ald.deductions
    revoked_deductions = ss_magi.revoked_deductions
    deductions = [
        deduction
        for deduction in above_the_line_deductions
        if deduction not in revoked_deductions
    ]
    # A tax unit dependent's deductions are on their own return.
    total_deductions = tax_unit_non_dep_add(
        tax_unit,
        period,
        deductions,
        include_dependents=irs.ald.filer_amounts_recorded_on_dependents,
    )
    return gross_income - total_deductions


class taxable_ss_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Modified adjusted gross income (SS)"
    unit = USD
    documentation = "Income used to determine taxability of Social Security."
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/pdf/USCODE-2024-title26-subtitleA-chap1-subchapB-partII-sec86.pdf#page=2",
        "https://uscode.house.gov/us/usc/t26/s131/",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2025.pdf#page=32",
    )

    def formula(tax_unit, period, parameters):
        # 26 U.S.C. 86(b)(2) defines this as adjusted gross income with
        # certain items added back, with no floor at zero, and the Social
        # Security Benefits Worksheet in the Form 1040 instructions combines
        # the income lines (capital loss on line 7a included) without one.
        # Income below zero therefore lowers combined income.
        return taxable_ss_magi_amount(tax_unit, period, parameters)
