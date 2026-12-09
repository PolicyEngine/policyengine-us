from policyengine_us.model_api import *


class ri_property_tax_dependent_railroad_benefits(Variable):
    value_type = float
    entity = TaxUnit
    label = "Rhode Island property tax credit tier 1 railroad benefits of tax unit dependents"
    unit = USD
    documentation = (
        "Tier 1 railroad retirement benefits that a tax unit's dependents "
        "receive. A dependent's benefits stay out of the claimant's federal "
        "adjusted gross income, and R.I. Gen. Laws 44-33-3(6) counts all "
        "income of all persons of a household. 44-33-3(7) counts the gross "
        "amount of the benefits, so a dependent's repayment does not lower "
        "their other income: each dependent's net repayment is floored at "
        "zero, the gross amount the net input allows."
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
        dependent = person("is_tax_unit_dependent", period)
        benefits = person("railroad_social_security_equivalent_benefits", period)
        # Candidate: us-ri:property-tax-relief-benefit-repayments
        return tax_unit.sum(dependent * max_(benefits, 0))
