from policyengine_us.model_api import *


class me_medicaid_worker_temporary_or_retroactive(Variable):
    entity = Person
    value_type = bool
    definition_period = MONTH
    defined_for = StateCode.ME
    label = "Temporary or retroactive MaineCare working disabled coverage"
    documentation = "Report coverage months exempt under Part 7, §6.4.II.D."
    reference = "https://regulations.justia.com/states/maine/10/144/chapter-332/part-7/section-144-332-7-6/"

    def formula(person, period, parameters):
        # The exemption applies only to months identified as temporary
        # or retroactive, even when regular coverage follows immediately.
        return False
