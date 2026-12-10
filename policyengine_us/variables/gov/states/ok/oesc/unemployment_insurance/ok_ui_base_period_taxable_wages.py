from policyengine_us.model_api import *


class ok_ui_base_period_taxable_wages(Variable):
    """Taxable wages paid in Oklahoma's standard base period for the
    40 O.S. 2-207 monetary tests. This differs from total base-period wages:
    enter only wages subject to UI tax (for example, $25,000 when total wages
    are $36,000). This is a direct input PolicyEngine cannot derive from annual
    data; it defaults to zero.
    """

    value_type = float
    entity = Person
    label = "Oklahoma UI base-period taxable wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.OK
    reference = "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.rtf"
