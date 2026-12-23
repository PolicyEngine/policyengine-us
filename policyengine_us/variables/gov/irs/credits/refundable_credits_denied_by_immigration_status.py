from policyengine_us.model_api import *


class refundable_credits_denied_by_immigration_status(Variable):
    value_type = float
    entity = TaxUnit
    definition_period = YEAR
    label = "Refundable tax credits denied by immigration status"
    unit = USD
    documentation = (
        "The part of the earned income, child and American Opportunity tax "
        "credits that exceeds the filer's tax, when neither the filer nor a "
        "spouse on a joint return is a US citizen, US national or qualified "
        "alien. The credits still cancel the filer's income tax and "
        "self-employment tax."
    )
    reference = (
        "https://public-inspection.federalregister.gov/2026-26208.pdf#page=77",
        "https://uscode.house.gov/us/usc/t8/s1611/",
        "https://uscode.house.gov/us/usc/t8/s1641/",
    )

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.credits
        # A reform can take a credit off the refundable list.
        credits = [
            credit
            for credit in p.refund_requires_qualified_status
            if credit in p.refundable
        ]
        if not credits:
            return 0

        # 26 CFR 1.32-4(b)(4): one qualifying spouse is enough on a joint return.
        # The model has no separate status for US nationals.
        person = tax_unit.members
        qualifies = person("is_citizen_or_legal_immigrant", period)
        head = person("is_tax_unit_head", period)
        spouse = person("is_tax_unit_spouse", period)
        joint = tax_unit("tax_unit_is_joint", period)
        filer_qualifies = tax_unit.any(head & qualifies) | (
            joint & tax_unit.any(spouse & qualifies)
        )

        # 26 CFR 1.32-4(c): add up the credits, then compare them with the tax
        # that subtitle A imposes after nonrefundable credits. That includes
        # self-employment tax, but not Social Security and Medicare tax on
        # unreported tips and wages (subtitle C). The Additional Medicare Tax on
        # self-employment income is left out: it starts at $125,000 of earnings
        # or more, where other tax is usually more than these credits. A spouse
        # who files separately owes their own self-employment tax.
        claimed = add(tax_unit, period, credits)
        self_employment_tax = person("self_employment_tax", period)
        tax = (
            tax_unit("income_tax_before_refundable_credits", period)
            - tax_unit("unreported_payroll_tax", period)
            + tax_unit.sum(head * self_employment_tax)
            + joint * tax_unit.sum(spouse * self_employment_tax)
        )
        return where(filer_qualifies, 0, max_(0, claimed - tax))
