from policyengine_us.model_api import *


class fl_tca_is_payee(Variable):
    value_type = bool
    entity = Person
    label = "Is the Florida TCA parent or relative payee"
    definition_period = MONTH
    reference = "https://ffic.myflfamilies.com/manual/2400.pdf#page=30"
    documentation = """
    By default, a parent who lives with their own child is the payee, unless
    the parent meets the age limits for a minor child and lives with somebody
    who doesn't, because that person is then paid for them. Set this input for a
    relative payee, or when a parent's role is different.
    An entry for one person sets everybody without an entry to false, so enter
    it for each person in the run.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        parent = person("own_children_in_household", period.this_year) > 0
        minor_child = person("fl_tca_minor_child", period)
        other_payee = person.spm_unit.any(~minor_child)
        return parent & ~(minor_child & other_payee)
