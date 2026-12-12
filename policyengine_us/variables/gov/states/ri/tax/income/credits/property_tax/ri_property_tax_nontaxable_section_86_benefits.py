from policyengine_us.model_api import *


class ri_property_tax_nontaxable_section_86_benefits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island property tax credit Social Security and tier 1 railroad benefits outside federal AGI"
    unit = USD
    documentation = (
        "Every member's Social Security and tier 1 railroad retirement "
        "benefits, less the taxable part that the claimant's federal adjusted "
        "gross income holds. R.I. Gen. Laws 44-33-3(6) counts all income of "
        "all persons of a household, and 44-33-3(7) counts the gross amount "
        "of the benefits, so a repayment does not lower any other benefits: "
        "each person's net repayment of either kind is floored at zero, the "
        "gross amount the net inputs allow."
    )
    definition_period = YEAR
    reference = (
        # 44-33-3(6) and (7): the gross amount of "Railroad Retirement Act
        # benefits" and "all payments received under the federal Social
        # Security Act" by all persons of a household.
        "http://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm",
        # Part 5: "all income received by you and all other persons living in
        # your household"; line 24 takes Social Security and Railroad
        # Retirement benefits, taxable and nontaxable.
        "https://tax.ri.gov/sites/g/files/xkgbur541/files/2026-01/2025%201040H_w.pdf#page=2",
    )
    defined_for = StateCode.RI

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        # Candidate: us-ri:property-tax-relief-benefit-repayments
        gross_benefits = max_(person("social_security", period), 0) + max_(
            person("railroad_social_security_equivalent_benefits", period), 0
        )
        # The head's and spouse's only: a dependent's benefits are outside the
        # claimant's AGI.
        taxable_benefits = add(
            tax_unit,
            period,
            [
                "tax_unit_taxable_social_security",
                "tax_unit_taxable_railroad_social_security_equivalent_benefits",
            ],
        )
        return tax_unit.sum(gross_benefits) - taxable_benefits
