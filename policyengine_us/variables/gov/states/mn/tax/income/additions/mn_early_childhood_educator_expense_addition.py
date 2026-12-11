from policyengine_us.model_api import *


class mn_early_childhood_educator_expense_addition(Variable):
    value_type = float
    entity = TaxUnit
    label = "Minnesota early childhood educator expense addition"
    unit = USD
    documentation = (
        "The part of the federal educator expense deduction that the head "
        "and spouse claimed as early childhood educators. Minnesota adds it "
        "back on Schedule M1NC line 1, which reaches Schedule M1M line 11 "
        "through M1NC line 41. A person with both kinds of expenses adds "
        "back the share of their federal deduction that their early "
        "childhood expenses make up of their educator expenses."
    )
    definition_period = YEAR
    reference = (
        "https://www.revisor.mn.gov/statutes/cite/290.01#stat.290.01.31",
        # 2026 Schedule M1NC, lines 1 and 41
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1nc-26_1.pdf#page=2",
        # 2026 Schedule M1NC instructions, line 1
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1nc-26_1.pdf#page=3",
        # 2026 Schedule M1M, line 11
        "https://www.revenue.state.mn.us/sites/default/files/2026-12/m1m-26_0.pdf#page=1",
    )
    defined_for = StateCode.MN

    def formula(tax_unit, period, parameters):
        p = parameters(
            period
        ).gov.states.mn.tax.income.additions.early_childhood_educator_expense
        if not p.in_effect:
            return 0
        person = tax_unit.members
        expenses = max_(0, person("educator_expense", period))
        early_childhood = clip(
            person("early_childhood_educator_expense", period), 0, expenses
        )
        share = np.divide(
            early_childhood,
            expenses,
            out=np.zeros_like(expenses),
            where=expenses > 0,
        )
        deduction = person("educator_expense_ald_person", period)
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return tax_unit.sum(deduction * share * head_or_spouse)
