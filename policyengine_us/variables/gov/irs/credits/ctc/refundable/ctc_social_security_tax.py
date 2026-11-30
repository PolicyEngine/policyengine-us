from policyengine_us.model_api import *


class ctc_social_security_tax(Variable):
    value_type = float
    entity = TaxUnit
    label = "Refundable Child Tax Credit Social Security Tax"
    unit = USD
    documentation = (
        "Social Security taxes considered in the Child Tax Credit calculation: "
        "the head's and, on a joint return, the spouse's (Schedule 8812 "
        "Part II-B, lines 21 to 23, less the excess withheld on Schedule 3). "
        "From 2025, employee Social Security tax is already net of the "
        "excess withholding credit, and only half of the Additional Medicare "
        "Tax on self-employment income counts. "
        "Section 24(d)(2)(A) counts the taxpayer's own payroll taxes, so a "
        "tax unit dependent's payroll taxes, which are figured on the "
        "dependent's own wages and own return, are left out."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/24#d_2",
        "https://www.irs.gov/pub/irs-prior/f1040s8--2024.pdf#page=2",
        "https://www.irs.gov/pub/irs-prior/i1040s8--2024.pdf#page=9",
        "https://www.irs.gov/pub/irs-prior/i1040s8--2025.pdf#page=9",
        "https://www.irs.gov/pub/irs-prior/f8959--2025.pdf#page=1",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.credits.ctc.refundable.social_security
        added = tax_unit_non_dep_add(tax_unit, period, p.add)
        subtracted = tax_unit_non_dep_add(tax_unit, period, p.subtract)
        return added - subtracted

    def formula_2025(tax_unit, period, parameters):
        subtotal = ctc_social_security_tax.formula(tax_unit, period, parameters)
        irs = parameters(period).gov.irs
        ctc_payroll = irs.credits.ctc.refundable.social_security
        medicare = irs.payroll.medicare.additional
        threshold = medicare.exclusion[tax_unit("filing_status", period)]
        wages = tax_unit_non_dep_sum("payroll_tax_gross_wages", tax_unit, period)
        net_self_employment = tax_unit_non_dep_sum(
            "taxable_self_employment_income", tax_unit, period
        )

        # Form 8959 applies the threshold to wages first.
        wage_tax = medicare.rate * max_(0, wages - threshold)
        remaining_threshold = max_(0, threshold - wages)
        self_employment_tax = medicare.rate * max_(
            0, net_self_employment - remaining_threshold
        )
        # Limit the self-employment portion to what's left of the return's
        # Additional Medicare Tax after the wage portion.
        total_tax = tax_unit("additional_medicare_tax", period)
        self_employment_tax = min_(self_employment_tax, max_(0, total_tax - wage_tax))
        excluded_share = 1 - ctc_payroll.additional_medicare_self_employment_share
        return subtotal - (
            ("additional_medicare_tax" in ctc_payroll.add)
            * excluded_share
            * self_employment_tax
        )
