from policyengine_us.model_api import *


class ks_dependent_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas dependent exemptions"
    unit = USD
    definition_period = YEAR
    reference = (
        # K.S.A. 79-32,121(a)(3), 2024 on: $2,320 for each dependent.
        "https://www.ksrevisor.gov/statutes/chapters/ch79/079_032_0121.html",
        "https://ksrevisor.gov/statutes/chapters/ch79/079_032_0121b.html",
        # K.S.A. 79-32,121(a), 2021-2023: $2,250 for each federal exemption.
        "https://kslegislature.gov/li_2024s/b2023_24/statute/079_000_0000_chapter/079_032_0000_article/079_032_0121_section/079_032_0121_k/",
        "https://www.kslegislature.gov/li_2022/b2021_22/measures/documents/hb2239_enrolled.pdf#page=38",
        # IRC 152(b)(1): no dependents on a return that can be claimed.
        "https://www.law.cornell.edu/uscode/text/26/152#b_1",
        "https://www.ksrevenue.gov/pdf/ip24.pdf#page=6",
        "https://www.ksrevenue.gov/pdf/ip26.pdf#page=6",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ks.tax.income.exemptions
        # K.S.A. 79-32,121 and 79-32,121b allow the exemption for each
        # dependent "for which such taxpayer is entitled to a deduction"
        # federally; under IRC 152(b)(1) a return on which the filer (or, if
        # joint, either spouse) can be claimed has none ("enter '0' in the
        # number of dependents box"), unless the would-be claimant meets the
        # filing exception (Publication 501, Dependent Taxpayer Test).
        no_dependents = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependents = where(no_dependents, 0, tax_unit("tax_unit_dependents", period))
        if p.by_filing_status.in_effect:
            return dependents * p.by_filing_status.dependent
        return dependents * p.consolidated.amount
