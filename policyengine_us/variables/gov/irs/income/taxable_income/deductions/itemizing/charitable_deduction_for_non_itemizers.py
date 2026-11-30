from policyengine_us.model_api import *


class charitable_deduction_for_non_itemizers(Variable):
    value_type = float
    entity = TaxUnit
    label = "Charitable deduction for non-itemizers"
    unit = USD
    documentation = (
        "Charitable deduction for non-itemizers under 26 U.S.C. 170(p), taken "
        "from adjusted gross income (2021 Form 1040 line 12b, and from 2026). "
        "The 2020 deduction for non-itemizers is above the line: "
        "charitable_contributions_ald."
    )
    definition_period = YEAR
    reference = (
        "https://www.govinfo.gov/content/pkg/USCODE-2024-title26/html/USCODE-2024-title26-subtitleA-chap1-subchapB-partVI-sec170.htm",
        "https://www.irs.gov/pub/irs-prior/i1040gi--2021.pdf#page=32",
        "https://www.govinfo.gov/content/pkg/PLAW-119publ21/pdf/PLAW-119publ21.pdf#page=165",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.deductions.itemized.charity
        # § 170(p) only allows cash contributions to § 170(b)(1)(A) organizations.
        # Known limitation: gifts to 509(a)(3) supporting orgs and donor-advised
        # funds cannot be separated with current inputs.
        filing_status = tax_unit("filing_status", period)
        joint = filing_status == filing_status.possible_values.JOINT
        person = tax_unit.members
        filer = person("is_tax_unit_head", period) | (
            tax_unit.project(joint) & person("is_tax_unit_spouse", period)
        )
        # A one-person return can have a minor as its filer.
        eligible = (filer & ~person("is_tax_unit_dependent", period)) | (
            tax_unit.project(tax_unit.nb_persons() == 1)
        )
        cash = person("resolved_charitable_cash_donations_50_pct", period)
        return min_(
            p.non_itemizers_amount[filing_status],
            tax_unit.sum(where(eligible, cash, 0)),
        )

    def formula_2026(tax_unit, period, parameters):
        deduction = charitable_deduction_for_non_itemizers.formula(
            tax_unit, period, parameters
        )
        p = parameters(period).gov.irs.deductions.itemized.charity
        # Candidate: us:non-itemizer-charity-cash-ceiling
        # Section 170(p) excludes the floor and carryovers. Section 170(b)(1)(G)(i)
        # limits eligible cash using the contribution base for the current year.
        return min_(deduction, p.ceiling.all * tax_unit("positive_agi", period))
