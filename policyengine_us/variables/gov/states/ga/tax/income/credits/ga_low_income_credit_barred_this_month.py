from policyengine_us.model_api import *


class ga_low_income_credit_barred_this_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    defined_for = StateCode.GA
    label = "Barred from claiming the Georgia low income credit this month due to SNAP receipt or incarceration"
    reference = (
        "https://law.justia.com/codes/georgia/title-48/chapter-7a/section-48-7a-3/"
    )

    def formula(person, period, parameters):
        received_snap = person.spm_unit("receives_snap", period) | (
            person.spm_unit("snap", period) > 0
        )
        incarcerated = person("is_incarcerated", period)
        if not received_snap.any():
            return incarcerated
        participant = ~person("is_snap_excluded_member", period)
        return (received_snap & participant) | incarcerated
