from policyengine_us.model_api import *


class net_operating_loss_deduction_person(Variable):
    value_type = float
    entity = Person
    label = "Each filer's net operating loss deduction"
    unit = USD
    definition_period = YEAR
    reference = "https://uscode.house.gov/us/usc/t26/s172/#a"

    def formula(person, period, parameters):
        deduction = person.tax_unit("net_operating_loss_deduction", period)
        if not deduction.any():
            return person.empty_array()
        filer = on_federal_return(person, period)
        older = person("net_operating_loss_carryforward_before_2018", period)
        newer = person("net_operating_loss_carryforward_after_2017", period)
        own_old = filer * max_(0, older)
        allowed_new = deduction - person.tax_unit.sum(own_old)
        share = filer_share(person, period, max_(0, newer))
        return where(deduction > 0, own_old + allowed_new * share, 0)
