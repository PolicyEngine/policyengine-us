from policyengine_us.model_api import *


class ma_connector_care_medicaid_month(Variable):
    value_type = bool
    entity = Person
    definition_period = MONTH
    label = "MassHealth coverage excluding ConnectorCare for the month"
    reference = (
        "https://www.mahealthconnector.org/wp-content/uploads/amended-956CMR12.00.pdf#page=13",
        "https://www.mahealthconnector.org/wp-content/uploads/Health-Connector-Guide-to-Subsidies-2027-ENG.pdf#page=1",
    )
    documentation = (
        "For otherwise eligible Marketplace members, mark every month of "
        "disqualifying Medicaid coverage for everyone in the tax unit. An "
        "entry can carry on into later months that have none, so enter false "
        "for the first month after the coverage ends. This calendar replaces "
        "transitional month counts for ConnectorCare only. Leave annual "
        "Medicaid enrollment off for part-year spells."
    )
