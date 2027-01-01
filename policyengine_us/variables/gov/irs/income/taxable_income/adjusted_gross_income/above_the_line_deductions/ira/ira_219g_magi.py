from policyengine_us.model_api import *


def ira_219g_magi_amount(tax_unit, period, parameters, excluded_sources=()):
    """Section 219(g) MAGI of the filers, leaving out any excluded sources."""
    irs = parameters(period).gov.irs
    sources = [
        s
        for s in irs.gross_income.sources
        if s
        not in [
            "taxable_social_security",
            "taxable_unemployment_compensation",
            *excluded_sources,
        ]
    ]
    if "taxable_unemployment_compensation" in irs.gross_income.sources:
        # 219(g)(3)(A)(ii): without regard to 85(c).
        sources.append("total_unemployment_compensation")
    person = tax_unit.members
    on_return = on_federal_return(person, period)
    gross = 0
    for source in sources:
        gross += on_return * max_(0, add(person, period, [source]))
    # Section 131 and IRS Notice 2014-7 leave qualified Medicaid waiver pay
    # out of gross income, and section 219(g)(3)(A) doesn't add it back.
    if (
        period.start.year >= 2014
        and "irs_employment_income" in irs.gross_income.sources
    ):
        gross -= on_return * person("excluded_medicaid_waiver_payments", period)
    gross = tax_unit.sum(gross)
    # 219(g)(3)(A)(i): after section 86 (benefits figured before the IRA
    # deduction, Pub. 590-A App. B Worksheet 1 line 17).
    gross += tax_unit("ira_219g_taxable_social_security", period)
    # Section 911 exclusions are disregarded for IRA MAGI.
    gross += tax_unit("section_911_excluded_income", period)
    deductions = [
        d for d in irs.ald.deductions if d not in irs.ald.ira.magi_excluded_deductions
    ]
    magi = gross - tax_unit_non_dep_add(
        tax_unit,
        period,
        deductions,
        include_dependents=irs.ald.filer_amounts_recorded_on_dependents,
    )
    if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
        magi += add(tax_unit, period, ["filer_basic_income"])
    return magi


class ira_219g_magi(Variable):
    value_type = float
    entity = TaxUnit
    label = "Modified AGI for the IRC 219(g) IRA deduction phase-out"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/219#g_3_A",
        "https://uscode.house.gov/us/usc/t26/s131/",
        "https://www.irs.gov/pub/irs-drop/n-14-07.pdf",
        "https://www.irs.gov/publications/p590a",
    )

    def formula(tax_unit, period, parameters):
        return ira_219g_magi_amount(tax_unit, period, parameters)
