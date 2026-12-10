from policyengine_us.model_api import *


class ok_ui_waiting_week_already_served(Variable):
    value_type = bool
    entity = Person
    label = "Oklahoma UI waiting week already served"
    documentation = (
        "Whether the claimant completed the unpaid waiting week in the same "
        "benefit year before the unemployment weeks represented by "
        "weeks_unemployed (including a waiting week in the prior calendar "
        "year). Defaults to false for a new claim."
    )
    definition_period = YEAR
    defined_for = StateCode.OK
    reference = (
        # 40 O.S. § 2-206, PDF pages 62-63
        "https://www.oklegislature.gov/OK_Statutes/CompleteTitles/os40.pdf#page=62",
    )
