from policyengine_us.model_api import *


class fl_tca_is_payee(Variable):
    value_type = bool
    entity = Person
    label = "Is the Florida TCA parent or relative payee"
    definition_period = MONTH
    reference = "https://ffic.myflfamilies.com/manual/2400.pdf#page=30"
    documentation = """
    By default, a parent who lives with their own child is the payee, unless
    the parent meets the age limits for a minor child, because another adult is
    then paid for them. Set this input for a relative payee, or when a parent's
    role is different.
    """
    defined_for = StateCode.FL

    def formula(person, period, parameters):
        parent = person("own_children_in_household", period.this_year) > 0
        return parent & ~person("fl_tca_minor_child", period)
