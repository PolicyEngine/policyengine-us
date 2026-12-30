from policyengine_us.model_api import *


class md_ui_election_judge_weekly_earnings(Variable):
    documentation = """
    The portion of gross weekly earnings paid for service as an election
    judge for a Maryland local board of elections. Direct input that
    PolicyEngine cannot derive from annual data.
    """

    value_type = float
    entity = Person
    label = "Maryland UI weekly local election judge earnings"
    unit = USD
    definition_period = YEAR
    default_value = 0
    defined_for = StateCode.MD
    reference = (
        "https://mgaleg.maryland.gov/2026RS/Statute_Web/gle/8-803.pdf#page=19",
    )
