from policyengine_us.model_api import *
from policyengine_us.variables.gov.irs.income.taxable_income.adjusted_gross_income.above_the_line_deductions.self_employed_health_insurance_ald_person import (
    form_7206_line_14,
)


class nj_self_employed_health_insurance_deduction(Variable):
    value_type = float
    entity = TaxUnit
    label = "New Jersey self-employed health insurance deduction"
    unit = USD
    definition_period = YEAR
    defined_for = StateCode.NJ
    documentation = (
        "The health insurance premiums the head and spouse paid as "
        "self-employed people, each limited to their earned income from the "
        "business that set up the plan. N.J.S.A. 54A:3-5 gives this deduction "
        "itself and doesn't refer to the federal one, so it stays if the "
        "federal deduction is repealed."
    )
    reference = (
        "https://pub.njleg.gov/bills/9899/PL99/222_.HTM",
        "https://www.nj.gov/treasury/taxation/njit13.shtml",
    )

    def formula(tax_unit, period, parameters):
        federal = ["self_employed_health_insurance_ald"]
        if above_the_line(parameters, period, federal):
            # The same amount, as computed or supplied for the federal return.
            return add(tax_unit, period, federal)
        person = tax_unit.members
        filer = person("is_tax_unit_head_or_spouse", period)
        return tax_unit.sum(filer * form_7206_line_14(person, period))
