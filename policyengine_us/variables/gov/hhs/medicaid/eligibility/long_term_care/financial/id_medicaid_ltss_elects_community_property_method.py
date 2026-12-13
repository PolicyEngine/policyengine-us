from policyengine_us.model_api import *


class id_medicaid_ltss_elects_community_property_method(Variable):
    value_type = bool
    entity = MaritalUnit
    label = "Idaho married institutional couple elects community-property method"
    definition_period = MONTH
    default_value = False
    documentation = (
        "True when a married Idaho couple (non-FSI dual-institutional couple "
        "or FSI couple not precluded by SSI/AABD receipt under IDAPA "
        "16.03.05.762) elects Idaho's community-property method under IDAPA "
        "16.03.05.761-.764 (for example, when a non-FSI couple elects "
        "community-property resource attribution and therefore must also use "
        "community-property income attribution for both spouses even if "
        "neither spouse exceeds the 300% special income limit individually). "
        "When true, both spouses' countable income is computed under the "
        "community-property split regardless of whether it raises or lowers "
        "either spouse's income. Defaults to false each month."
    )
    reference = "https://adminrules.idaho.gov/rules/current/16/160305.pdf#page=56"

    def formula(marital_unit, period, parameters):
        # A formula stops a one-month election from carrying into later months.
        return False
