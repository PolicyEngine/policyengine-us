from policyengine_us.model_api import *


class va_tanf_expected_to_finish_before_19(Variable):
    value_type = bool
    entity = Person
    label = "Expected to complete senior year before turning 19 for Virginia TANF"
    definition_period = MONTH
    defined_for = StateCode.VA
    documentation = (
        "Historical school exception. Supply true when the student is expected "
        "to complete senior year before the nineteenth birthday."
    )
    reference = "https://legacylis.virginia.gov/cgi-bin/legp604.exe?021+ful+CHAP0747"
