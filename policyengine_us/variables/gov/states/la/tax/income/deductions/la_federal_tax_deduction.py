from policyengine_us.model_api import *


class la_federal_tax_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Louisiana federal tax deduction"
    unit = USD
    definition_period = YEAR
    reference = [
        "https://dam.ldr.la.gov/taxforms/IT540iWEB(2022)D1.pdf#page=2",  # 2022 repealed
        "https://dam.ldr.la.gov/taxforms/IT540i(2021)%20Instructions.pdf#page=3",  # 2021 line 9
        "https://law.justia.com/codes/louisiana/2021/revised-statutes/title-47/rs-298/",  # (3)
        # R.S. 47:293(4) as in force in May 2021.
        "https://web.archive.org/web/20210512150116/https://www.legis.la.gov/Legis/Law.aspx?d=101760",
    ]
    defined_for = StateCode.LA

    def formula(tax_unit, period, parameters):
        tax_before_refundable_credits = tax_unit(
            "income_tax_before_refundable_credits", period
        )
        # R.S. 47:293(4) defined federal income tax liability as "the total
        # amount of tax due to the United States" on the individual return,
        # with a closed list of exceptions. The repayment of excess advance
        # premium tax credit is part of that tax (26 U.S.C. 36B(f)(2)) and is
        # not on the list, so it stays in, though line 4b of the 2021 Federal
        # Income Tax Deduction Worksheet subtracts it.
        reductions = add(
            tax_unit,
            period,
            ["form_4972_lumpsum_distributions"],
        )
        amount = max_(0, tax_before_refundable_credits - reductions)

        # The deduction was discontinued in 2022
        p = parameters(period).gov.states.la.tax.income.deductions.federal_tax
        return amount * p.availability
