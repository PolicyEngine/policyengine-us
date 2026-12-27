from policyengine_us.model_api import *


class ks_personal_exemptions(Variable):
    value_type = float
    entity = TaxUnit
    label = "Kansas personal exemptions"
    unit = USD
    definition_period = YEAR
    reference = (
        # K.S.A. 79-32,121(a)(1)-(2) and (b)(1), 2024 on.
        "https://www.ksrevisor.gov/statutes/chapters/ch79/079_032_0121.html",
        "https://ksrevisor.gov/statutes/chapters/ch79/079_032_0121b.html",
        # K.S.A. 79-32,121(a), 2021-2023: $2,250 "for each exemption for which
        # such individual is entitled to a deduction" federally.
        "https://kslegislature.gov/li_2024s/b2023_24/statute/079_000_0000_chapter/079_032_0000_article/079_032_0121_section/079_032_0121_k/",
        # IRC 2(b)(1): a head of household "is not a surviving spouse".
        "https://www.law.cornell.edu/uscode/text/26/2#b_1",
        "https://www.ksrevenue.gov/pdf/ip24.pdf#page=6",
        "https://www.ksrevenue.gov/pdf/ip26.pdf#page=6",
        "https://www.ksrevenue.gov/faqs-taxii.html",
    )
    defined_for = StateCode.KS

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.states.ks.tax.income.exemptions
        if p.by_filing_status.in_effect:
            # K.S.A. 79-32,121(a)(1)-(2): $18,320 for a joint return and $9,160
            # for every other filer. A claimable taxpayer keeps it: they "will
            # qualify for the personal exemption allowance" (Kansas Department
            # of Revenue FAQ).
            filing_status = tax_unit("filing_status", period)
            base_amount = p.by_filing_status.amount[filing_status]
            # 79-32,121(b)(1) adds $2,320 for a federal head of household "as
            # defined in 26 U.S.C. § 2(b)", which leaves out a surviving
            # spouse; the 2026 booklet (p.6) has a surviving spouse check the
            # Head of Household box, and the K-40 (p.19) then adds $2,320.
            # Candidate: us-ks:surviving-spouse-head-of-household-exemption
            head_of_household = (
                filing_status == filing_status.possible_values.HEAD_OF_HOUSEHOLD
            )
            return (
                base_amount
                + head_of_household * p.by_filing_status.hoh_additional_amount
            )
        # 2021-2023: ks_count_exemptions counts every federal exemption, the
        # dependents' included, at the same $2,250. The filers' own share is
        # that count less the dependents that ks_dependent_exemptions prices.
        no_dependents = tax_unit(
            "head_or_spouse_is_dependent_elsewhere_without_filing_exception", period
        )
        dependents = where(no_dependents, 0, tax_unit("tax_unit_dependents", period))
        count = tax_unit("ks_count_exemptions", period)
        return (count - dependents) * p.consolidated.amount
