from policyengine_us.model_api import *


class md_ccs_scheduled_weekly_copay(Variable):
    value_type = float
    entity = Person
    unit = USD
    label = "Maryland CCS scheduled weekly copayment before exemptions and income cap"
    definition_period = MONTH
    defined_for = "md_ccs_eligible_child"
    reference = (
        "https://regs.maryland.gov/us/md/exec/comar/13A.14.06.12",
        "https://msde.maryland.gov/media/26602#page=5",
    )

    def formula(person, period, parameters):
        p = parameters(period).gov.states.md.msde.ccs.copay
        eligible = person("md_ccs_eligible_child", period)
        age = person("age", period.this_year)
        rank = person.get_rank(person.spm_unit, age, condition=eligible)
        owes_copay = eligible & (rank < p.max_children_with_copay)
        service_unit = person("md_ccs_service_unit", period)
        return where(owes_copay, p.weekly_amount[service_unit], 0)
