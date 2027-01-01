from policyengine_us.model_api import *
from policyengine_us.tools.state_eitc_helpers import eitc_filing_status_eligible


class ok_federal_eitc_eligible(Variable):
    value_type = bool
    entity = TaxUnit
    label = "Eligible for federal EITC for the Oklahoma EITC computation"
    definition_period = YEAR
    reference = (
        # 68 O.S. 2357.43
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=407197",
        # 2026 Form 511-EIC, eligibility under the 2020 federal rules
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-EIC.pdf#page=1",
        # IRC 32(c)(1)(E), the filer's and spouse's identification numbers
        "https://uscode.house.gov/us/usc/t26/s32/#c-1-E",
    )
    defined_for = StateCode.OK
    documentation = """
    Overall eligibility for federal EITC using FROZEN 2020 parameters.

    This combines all eligibility tests for the Oklahoma EITC computation:
    1. Demographic eligibility (age requirements)
    2. Investment income eligibility (must be <= $3,650 in 2020)
    3. Filing status (separate filers generally not eligible in 2020)
    4. Identification (the filer and any spouse need a Social Security number)

    Note: Uses 2020 federal eligibility rules from tax year 2022 (HB 2962,
    section 2), and for 2020 itself. For 2021 and for years before 2020 it
    is the federal eligibility for that year.
    """

    def formula(tax_unit, period, parameters):
        p_ok = parameters(period).gov.states.ok.tax.income.credits.earned_income
        # HB 2962 freezes the federal requirements at 2020 law from 2022.
        # Before that, the credit is 5% of the federal credit as allowed.
        if not p_ok.uses_2020_federal_law:
            return tax_unit("eitc_eligible", period)
        # Use FROZEN 2020 parameters per Oklahoma statute
        eitc = parameters.gov.irs.credits.eitc("2020-01-01")
        # Check investment income eligibility
        investment_income_eligible = tax_unit(
            "ok_federal_eitc_investment_income_eligible", period
        )
        # Check demographic (age) eligibility
        demographic_eligible = tax_unit("ok_federal_eitc_demographic_eligible", period)
        # The frozen 2020 law predates the separated-spouse exception.
        marital_eligible = eitc_filing_status_eligible(
            tax_unit,
            period,
            parameters,
            separate_filer_eligible=eitc.eligibility.separate_filer,
        )
        marital_eligible &= ~tax_unit(
            "eitc_childless_filer_with_spouse_on_another_return", period
        )
        # IRC 32(c)(1)(E) and 32(m), part of the 2020 law: the filer and any
        # spouse need a social security number valid for the EITC.
        filer_has_ssn = tax_unit("filer_meets_eitc_identification_requirements", period)
        return (
            demographic_eligible
            & investment_income_eligible
            & marital_eligible
            & filer_has_ssn
        )
