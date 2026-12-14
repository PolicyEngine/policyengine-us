from policyengine_us.model_api import *


class ok_federal_eitc_with_prior_year_earned_income(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Federal EITC with prior-year earned income for the Oklahoma EITC computation"
    )
    unit = USD
    definition_period = YEAR
    reference = (
        # 68 O.S. 2357.43 adopts the federal requirements in effect for 2020.
        "https://www.oscn.net/applications/oscn/DeliverDocument.asp?CiteID=407197",
        # Pub. L. 116-260, div. EE, sec. 211, printed as a note to 26 U.S.C. 32
        # in the 2020 edition of the United States Code.
        "https://www.govinfo.gov/content/pkg/USCODE-2020-title26/html/USCODE-2020-title26-subtitleA-chap1-subchapA-partIV-subpartC-sec32.htm",
        # PDF pages 1-2
        "https://oklahoma.gov/content/dam/ok/en/tax/documents/forms/individuals/current/511-EIC.pdf#page=1",
    )
    defined_for = StateCode.OK
    documentation = """
    The 2020-rules federal EITC computed with the preceding year's earned
    income in place of this year's, under section 211 of the Taxpayer
    Certainty and Disaster Tax Relief Act of 2020. Section 211(c)(2) leaves
    the rest of the computation unchanged, so the phase-out still tests the
    greater of this year's AGI and the substituted earned income.
    """

    def formula(tax_unit, period, parameters):
        # Sec. 211(b): the preceding year's IRC 32(c)(2) earned income, summed
        # over both spouses on a joint return.
        prior_earnings = tax_unit("ok_federal_eitc_prior_year_earned_income", period)
        agi = tax_unit("adjusted_gross_income", period)
        maximum = tax_unit("ok_federal_eitc_maximum", period)
        phase_in_rate = tax_unit("ok_federal_eitc_phase_in_rate", period)
        phase_out_rate = tax_unit("ok_federal_eitc_phase_out_rate", period)
        phase_out_start = tax_unit("ok_federal_eitc_phase_out_start", period)
        phased_in = min_(maximum, max_(0, prior_earnings) * phase_in_rate)
        phase_out_income = max_(prior_earnings, agi)
        reduction = phase_out_rate * max_(0, phase_out_income - phase_out_start)
        return min_(phased_in, max_(0, maximum - reduction))
