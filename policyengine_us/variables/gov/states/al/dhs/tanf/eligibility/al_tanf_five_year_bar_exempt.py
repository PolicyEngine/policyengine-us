from policyengine_us.model_api import *


class al_tanf_five_year_bar_exempt(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "Exempt from the Alabama TANF five-year immigration bar"
    documentation = (
        "Use for a verified exception that the immigration status alone does "
        "not identify, such as a qualifying military connection, credited "
        "work quarters for a lawful permanent resident, or eligible entry "
        "before August 22, 1996. This confirms eligibility even when the status "
        "list lacks a category for a certified trafficking victim."
    )
    reference = (
        # Rule 660-2-2-.17, PDF pages 14–15.
        "https://admincode.legislature.state.al.us/api/chapter/660-2-2#page=14",
        "https://dhr.alabama.gov/wp-content/uploads/2024/09/2024-State-Plan-TANF.pdf#page=15",
    )
