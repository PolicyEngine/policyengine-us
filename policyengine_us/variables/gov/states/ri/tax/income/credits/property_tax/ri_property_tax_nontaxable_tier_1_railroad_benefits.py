from policyengine_us.model_api import *


class ri_property_tax_nontaxable_tier_1_railroad_benefits(Variable):
    value_type = float
    entity = TaxUnit
    label = (
        "Rhode Island property tax credit tier 1 railroad benefits outside federal AGI"
    )
    unit = USD
    documentation = (
        "Each member's tier 1 railroad retirement benefits that the "
        "claimant's federal adjusted gross income leaves out: the untaxed "
        "part for the head and spouse, and all of a dependent's. R.I. Gen. "
        "Laws 44-33-3(6) counts all income of all persons of a household, and "
        "44-33-3(7) counts the gross amount of the benefits, so one person's "
        "repayment does not lower any other income: each person's net "
        "repayment is floored at zero, the gross amount the net input allows."
    )
    definition_period = YEAR
    reference = (
        # 44-33-3(6) and (7): the gross amount of "Railroad Retirement Act
        # benefits" received by all persons of a household.
        "http://webserver.rilegislature.gov/Statutes/TITLE44/44-33/44-33-3.htm",
        # Part 5: "all income received by you and all other persons living in
        # your household"; line 24 takes Social Security and Railroad
        # Retirement benefits, taxable and nontaxable.
        "https://tax.ri.gov/sites/g/files/xkgbur541/files/2026-01/2025%201040H_w.pdf#page=2",
    )
    defined_for = StateCode.RI

    def formula(tax_unit, period, parameters):
        person = tax_unit.members
        benefits = person("railroad_social_security_equivalent_benefits", period)
        # Zero for a dependent, whose benefits are outside the claimant's AGI.
        taxable_benefits = person(
            "taxable_railroad_social_security_equivalent_benefits", period
        )
        # Candidate: us-ri:property-tax-relief-benefit-repayments
        return tax_unit.sum(max_(benefits - taxable_benefits, 0))
