from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.tax.federal_income.before_credits.pfic_deferred_tax import (
    without_pfic_entries,
)


class ia_fedtax_deduction(Variable):
    value_type = float
    entity = Person
    label = "Iowa deduction for selected components of federal income tax"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://revenue.iowa.gov/sites/default/files/2022-01/IA1040%2841-001%29.pdf",
        "https://revenue.iowa.gov/media/2650/download?inline#page=40",
        "https://revenue.iowa.gov/media/2650/download?inline#page=41",
        "https://revenue.iowa.gov/sites/default/files/2023-01/2022IA1040%2841001%29.pdf",
        "https://revenue.iowa.gov/media/2721/download?inline#page=40",
        "https://revenue.iowa.gov/media/2721/download?inline#page=41",
    )
    defined_for = StateCode.IA

    def formula(person, period, parameters):
        person = without_pfic_entries(person, period)
        # Iowa deducts the federal tax paid (IA 1040 line 31) and adds back
        # on line 28 the federal 1040 Schedule 2 taxes those payments also
        # covered, among them the excess advance premium tax credit repayment
        # (line 2), self-employment tax (line 4), additional Social
        # Security and Medicare tax (line 7), additional tax on IRAs and other
        # tax-favored accounts (line 8), Additional Medicare tax (line 11) and
        # other additional taxes (line 18); the net investment income tax
        # (line 12) is not added back. With payments equal to the liability,
        # the deduction is the federal income tax without the added-back taxes.
        # The federal income tax is after nonrefundable credits, including the
        # 2021 credit for other dependents, which reduces the liability paid.
        us_tax = person.tax_unit("income_tax_before_refundable_credits", period)
        # income_tax_before_refundable_credits never includes the
        # self-employment or Additional Medicare tax, so only the added-back
        # Schedule 2 taxes it does include are removed.
        added_back = add(
            person.tax_unit,
            period,
            [
                "excess_advance_ptc_repayment",
                "unreported_payroll_tax",
                "qualified_retirement_penalty",
                "recapture_of_investment_credit",
                "household_employment_tax",
            ],
        )
        agg_tax = max_(0.0, us_tax - added_back)
        # project agg_tax to head and spouse in net_tax variable
        is_head = person("is_tax_unit_head", period)
        is_spouse = person("is_tax_unit_spouse", period)
        net_tax = (is_head | is_spouse) * agg_tax
        # prorate net_tax among head and spouse according to net incomes
        fraction = person("ia_prorate_fraction", period)
        return fraction * net_tax
