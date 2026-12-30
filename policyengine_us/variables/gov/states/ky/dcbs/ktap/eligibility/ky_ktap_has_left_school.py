from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def left_school(person, period):
    """Each pupil's latest report through this month, including prior years.

    Once another family enters a month, Core gives everybody without an entry
    for it the default, and an earlier entry would no longer hold.
    """
    left = person("ky_ktap_has_left_school", period)
    known = np.zeros(person.count, dtype=bool)
    latest = np.zeros(person.count, dtype=bool)
    holder = person.simulation.get_holder("ky_ktap_has_left_school")
    months = {
        month
        for month in holder.get_input_periods(person.simulation.branch_name)
        if month.start <= period.start
    }
    for month in sorted(months, key=lambda month: month.start):
        entered = reported(person, "ky_ktap_has_left_school", month)
        if entered.any():
            value = person("ky_ktap_has_left_school", month)
            latest = where(entered, value, latest)
            known |= entered
    return where(known, latest, left)


class ky_ktap_has_left_school(Variable):
    value_type = bool
    entity = Person
    label = "Left secondary school without a diploma for Kentucky K-TAP"
    documentation = (
        "Enter true when a pupil leaves school and false on return. The latest "
        "report carries across January. Before April "
        "2023 a child of 16 or 17 had to attend school or be a graduate. Without "
        "an entry, the child counts as attending. A pupil of 18 counts only while "
        "in secondary school."
    )
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=1"
    defined_for = StateCode.KY
