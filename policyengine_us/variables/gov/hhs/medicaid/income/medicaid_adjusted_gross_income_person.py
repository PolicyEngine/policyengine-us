from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.dependent_gross_income import (
    positive_capital_gains,
)
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.irs_gross_income.social_security.dependent_taxable_ss_magi import (
    dependent_business_loss,
    dependent_net_capital_gains,
)


class medicaid_adjusted_gross_income_person(Variable):
    value_type = float
    entity = Person
    label = "Federal adjusted gross income for Medicaid MAGI household rules"
    unit = USD
    documentation = (
        "Each person's AGI for Medicaid MAGI-based income: their own gross "
        "income less their own above-the-line deductions "
        "(above_the_line_deductions_person). On a joint return a deduction "
        "that belongs to one spouse, such as their IRA deduction, lowers only "
        "that spouse's amount. A business loss is divided between the spouses "
        "as loss_ald_person divides it (see that variable), so it can lower "
        "both spouses' amounts. The head's and spouse's amounts add up to the "
        "return's AGI. "
        "A tax unit dependent's amount is "
        "their own income less their own person-level deductions, alimony "
        "paid included, and their own allowable business and capital losses. "
        "It can be negative; "
        "medicaid_household_income floors the household's total, not each "
        "person's amount."
    )
    definition_period = YEAR
    reference = (
        "https://www.law.cornell.edu/uscode/text/26/62",
        "https://www.ecfr.gov/current/title-42/section-435.603#p-435.603(e)",
        "https://www.irs.gov/pub/irs-prior/i1040sd--2025.pdf#page=3",
        "https://www.irs.gov/pub/irs-prior/i461--2025.pdf#page=1",
    )

    def formula(person, period, parameters):
        gross_income = person("medicaid_irs_gross_income", period)
        deductions = person("above_the_line_deductions_person", period)
        agi = gross_income - deductions
        p = parameters(period).gov.irs
        sources = p.gross_income.sources
        dependent = person("is_tax_unit_dependent", period)
        deduct_losses = "loss_ald" in p.ald.deductions

        if "capital_gains" in sources:
            gross_gains = positive_capital_gains(person, period)
            # Filers' losses are already in their above-the-line deductions.
            filer_gains = max_(0, person("capital_gains", period))
            agi = agi + filer_gains - gross_gains
            if dependent.any():
                own_net_gains = dependent_net_capital_gains(
                    person, period, p, sources, deduct_losses
                )
                if "non_sch_d_capital_gains" in sources:
                    own_net_gains = own_net_gains - max_(
                        0, person("non_sch_d_capital_gains", period)
                    )
                agi += dependent * (own_net_gains - filer_gains)

        if deduct_losses and dependent.any():
            agi -= dependent * dependent_business_loss(person, period, p, sources)

        if parameters(period).gov.contrib.ubi_center.basic_income.taxable:
            basic_income = person.tax_unit("basic_income", period)
            # Divided equally between the head and spouse, as in
            # adjusted_gross_income_person.
            agi += basic_income * filer_share(person, period, 0 * basic_income)

        return agi
