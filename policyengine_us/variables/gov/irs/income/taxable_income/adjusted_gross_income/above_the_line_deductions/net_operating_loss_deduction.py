from policyengine_us.model_api import *
from policyengine_us.tools.period_branch import get_override_branch


def without_net_operating_loss(tax_unit, period):
    return get_override_branch(
        tax_unit.simulation,
        "without_net_operating_loss",
        period,
        {"net_operating_loss_deduction": tax_unit.empty_array()},
    )


class net_operating_loss_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "Net operating loss deduction"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s172/#a"

    def formula(tax_unit, period, parameters):
        p = parameters(period).gov.irs.ald
        if "net_operating_loss_deduction" not in p.deductions:
            return tax_unit.empty_array()
        person = tax_unit.members
        older = person("net_operating_loss_carryforward_before_2018", period)
        newer = person("net_operating_loss_carryforward_after_2017", period)
        if not ((older > 0) | (newer > 0)).any():
            return tax_unit.empty_array()
        filer = on_federal_return(person, period)
        old_loss = tax_unit.sum(filer * max_(0, older))
        new_loss = tax_unit.sum(filer * max_(0, newer))
        if not p.net_operating_loss.limit_applies or not new_loss.any():
            return old_loss + new_loss

        # Recompute AGI and the choice to itemize without the loss. Section
        # 172(a)(2) also excludes the section 199A deduction from this limit.
        branch = without_net_operating_loss(tax_unit, period)
        remaining = (
            branch.calculate("adjusted_gross_income", period)
            - branch.calculate("exemptions", period)
            - branch.calculate("taxable_income_deductions", period)
            + branch.calculate("qualified_business_income_deduction", period)
            - old_loss
        )
        limit = p.net_operating_loss.limit_rate * max_(0, remaining)
        return old_loss + min_(new_loss, limit)
