from policyengine_us.model_api import *


class oh_529_plan_contributions_above_cap(Variable):
    value_type = float
    entity = TaxUnit
    label = "Ohio 529 contributions above individual beneficiary limits"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-revised-code/section-5747.70"
    documentation = (
        "Combine both spouses' contributions and prior unused amounts for each "
        "beneficiary, even on separate returns. Enter this return's share of "
        "the sum above the per-beneficiary limits. Leave blank for the pooled "
        "estimate if the split is unknown. Unused excess can be carried forward "
        "until deducted. Enter it next year for the contributing filer."
    )


class oh_529_plan_carryforward(Variable):
    value_type = float
    entity = Person
    label = "Unused Ohio 529 contributions brought forward"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.OH
    reference = "https://codes.ohio.gov/ohio-revised-code/section-5747.70"
    documentation = (
        "Include beneficiaries of prior contributions in the beneficiary count, "
        "counting each only once per contributor."
    )


class oh_529_plan_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Ohio deduction for contributions to 529 plans"
    unit = USD
    definition_period = YEAR
    reference = (
        "https://codes.ohio.gov/ohio-revised-code/section-5747.70",
        "https://dam.assets.ohio.gov/image/upload/v1767095693/tax.ohio.gov/forms/ohio_individual/individual/2025/it1040-booklet.pdf#page=24",
        "https://tax.ohio.gov/static/forms/ohio_individual/individual/2021/pit-it1040-booklet.pdf#page=18",
    )
    defined_for = StateCode.OH

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.oh.tax.income.deductions.plan_529_contributions
        contribution_amount = tax_unit_non_dep_add(
            tax_unit,
            period,
            ["investment_in_529_plan_indv", "oh_529_plan_carryforward"],
        )
        beneficiaries = tax_unit_non_dep_add(
            tax_unit, period, ["count_529_contribution_beneficiaries"]
        )
        cap = p.cap * beneficiaries
        excess = max_(0, tax_unit("oh_529_plan_contributions_above_cap", period))
        return min_(
            contribution_amount - min_(excess, max_(0, contribution_amount)), cap
        )
