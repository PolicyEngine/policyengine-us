from policyengine_us.model_api import *


class ms_ccpp_countable_short_term_disability(Variable):
    value_type = float
    entity = Person
    definition_period = MONTH
    unit = USD
    label = "Mississippi CCPP countable short-term disability payments"
    defined_for = StateCode.MS
    reference = "https://www.sos.ms.gov/adminsearch/ACCode/00000340c.pdf#page=28"

    def __init__(self, baseline_variable=None):
        super().__init__(baseline_variable)
        # Preserve exact cents through monthly proration.
        self.dtype = np.dtype(np.float64)

    def formula(person, period, parameters):
        # Rule 5.4 counts income "received by the parent(s) or responsible
        # adults of the child", so another dependent's payments don't count.
        head_or_spouse = person("is_tax_unit_head_or_spouse", period.this_year)
        parent = person("is_parent", period.this_year)
        payments = person("ms_ccpp_short_term_disability_payments", period)
        return where(head_or_spouse | parent, payments, 0)
