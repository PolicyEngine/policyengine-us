from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.de.dss.poc.de_poc_countable_income import (
    reported,
)


def left_school(person, period):
    """Each pupil's own latest entry of the year, up to this month.

    Once another family enters a month, Core gives everybody without an entry
    for it the default, and an earlier entry would no longer hold.
    """
    left = person("ky_ktap_has_left_school", period)
    known = np.zeros(person.count, dtype=bool)
    latest = np.zeros(person.count, dtype=bool)
    january = period.this_year.first_month
    for number in range(period.start.month):
        month = january.offset(number)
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
        "Enter true from the month in which a pupil leaves school. Before April "
        "2023 a child of 16 or 17 had to attend school or be a graduate. Without "
        "an entry, the child counts as attending. A pupil of 18 counts only while "
        "in secondary school."
    )
    definition_period = MONTH
    reference = "https://apps.legislature.ky.gov/law/kar/downloads/docs/10140/document.engrossed.pdf#page=1"
    defined_for = StateCode.KY
