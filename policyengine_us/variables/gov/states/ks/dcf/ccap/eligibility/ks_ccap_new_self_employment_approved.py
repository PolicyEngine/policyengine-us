from policyengine_us.model_api import *


class ks_ccap_new_self_employment_approved(Variable):
    value_type = bool
    entity = Person
    label = "Kansas CCAP approved new self-employment wage exception"
    definition_period = MONTH
    reference = (
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2835.htm",
        "https://content.dcf.ks.gov/ees/keesm/Current/keesm2810.htm#2820",
    )
    documentation = (
        "Set for each month in which DCF has approved the caretaker's new "
        "self-employment below the wage floor."
    )

    def formula(person, period, parameters):
        # Approval is specific to the benefit month.
        return False
