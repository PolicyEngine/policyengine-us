from policyengine_us.model_api import *


class wi_military_pay_subtraction_person(Variable):
    value_type = float
    entity = Person
    label = "Wisconsin armed forces pay subtraction for each person"
    unit = USD
    documentation = (
        "Schedule SB line 18. Military pay is part of wages "
        "(employment_income); military_service_income records it."
    )
    definition_period = YEAR
    defined_for = StateCode.WI
    reference = (
        # Subd. 56: active-duty basic, special and incentive pay (2021+).
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/56",
        # Subd. 57m: Guard and reserve 37 USC 204(a)(2) basic pay and 206 or
        # 206a inactive-duty training pay (2026+).
        "https://docs.legis.wisconsin.gov/statutes/statutes/71/i/05/6/b/57m",
        "https://www.revenue.wi.gov/TaxForms2021/2021-ScheduleSB-Inst.pdf#page=9",
        "https://www.revenue.wi.gov/TaxForms2025/2025-ScheduleSB-Inst.pdf#page=8",
        "https://www.revenue.wi.gov/TaxForms2026/2026-ScheduleSB-Inst.pdf#page=8",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.wi.tax.income.subtractions.military_pay
        military_pay = max_(0, person("military_service_income", period))
        inactive_duty = min_(
            max_(0, person("wi_military_reserve_inactive_duty_pay", period)),
            military_pay,
        )
        active_duty = military_pay - inactive_duty
        subtractable = active_duty + p.inactive_duty_in_effect * inactive_duty
        # Subtractions reach only pay in the filer's federal adjusted gross
        # income, which leaves out a dependent's income (irs_gross_income);
        # a dependent's pay belongs on the dependent's own return.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period)
        return head_or_spouse * subtractable
