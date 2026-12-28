from policyengine_us.model_api import *


class fl_ui_base_period_wages(Variable):
    documentation = """
    Total wages paid for insured work in the first four of the last five
    completed calendar quarters preceding the benefit year. Leave out wages
    that an earlier claim already used: wages reassigned to the quarter in
    which they were earned can be used in only one base period (Fla. Admin.
    Code r. 73B-11.016(1)(b)). PolicyEngine cannot derive base period wages
    from annual data, so this is a direct input rather than a computed value.
    """

    value_type = float
    entity = Person
    label = "Florida UI base period wages"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.FL
    reference = (
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0443/Sections/0443.036.html",
        "https://www.leg.state.fl.us/statutes/index.cfm?App_mode=Display_Statute&URL=0400-0499/0443/Sections/0443.111.html",
        "https://www.law.cornell.edu/regulations/florida/Fla-Admin-Code-Ann-R-73B-11-016",
    )
