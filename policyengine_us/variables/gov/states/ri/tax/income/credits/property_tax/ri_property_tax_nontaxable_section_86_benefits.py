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
        "gross amount the net inputs allow. A tax unit total entered without "
        "the members' amounts counts at that total."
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

        def gross_benefits(member_variable, tax_unit_variable):
            # Candidate: us-ri:property-tax-relief-benefit-repayments
            members_gross = tax_unit.sum(max_(person(member_variable, period), 0))
            # The tax unit's amount nets repayments, so it exceeds the members'
            # gross amounts only when it was entered without them.
            return max_(members_gross, tax_unit(tax_unit_variable, period))

        title_ii = gross_benefits("social_security", "tax_unit_social_security")
        tier_1 = gross_benefits(
            "railroad_social_security_equivalent_benefits",
            "tax_unit_railroad_social_security_equivalent_benefits",
        )
        # What AGI holds: irs_gross_income counts each person's positive amount
        # and leaves a dependent's out.
        in_agi = max_(person("taxable_social_security", period), 0) + max_(
            person("taxable_railroad_social_security_equivalent_benefits", period), 0
        )
        is_dependent = person("is_tax_unit_dependent", period)
        return title_ii + tier_1 - tax_unit.sum(in_agi * ~is_dependent)
