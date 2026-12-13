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
        "gross amount the net inputs allow. A nonzero tax unit total above "
        "the members' net sum adds the difference, a benefit entered for no "
        "one member."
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
        claimant = ~person("is_tax_unit_dependent", period)
        agi_sources = parameters(period).gov.irs.gross_income.sources

        def outside_agi(benefit, tax_unit_total, taxable_benefit):
            # Candidate: us-ri:property-tax-relief-benefit-repayments
            members = person(benefit, period)
            net = tax_unit.sum(members)
            # The tax unit's total is the members' net sum unless a caller
            # enters it. Any excess is a benefit entered for no member. A total
            # entered for one tax unit gives every unit without one a total of
            # zero, so a zero total says nothing about unassigned benefits.
            total = tax_unit(tax_unit_total, period)
            unassigned = where(total == 0, 0, max_(total - net, 0))
            gross = tax_unit.sum(max_(members, 0)) + unassigned
            # A source that a reform takes out of gross income is not in AGI.
            if taxable_benefit not in agi_sources:
                return gross
            # As in irs_gross_income, AGI holds the head's and spouse's
            # positive amounts, and a dependent's stay out.
            in_agi = tax_unit.sum(claimant * max_(person(taxable_benefit, period), 0))
            # A taxable amount entered without its gross benefit is in AGI
            # already, and takes nothing off the other income.
            return max_(gross - in_agi, 0)

        return outside_agi(
            "social_security",
            "tax_unit_social_security",
            "taxable_social_security",
        ) + outside_agi(
            "railroad_social_security_equivalent_benefits",
            "tax_unit_railroad_social_security_equivalent_benefits",
            "taxable_railroad_social_security_equivalent_benefits",
        )
