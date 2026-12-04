from policyengine_us.model_api import *


class in_medicaid_ltss_partnership_home_equity_disregard(Variable):
    value_type = float
    entity = Person
    label = "Indiana Medicaid LTSS Partnership home-equity disregard"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    default_value = 0
    documentation = (
        "Dollar amount of home equity protected under a qualified Indiana "
        "Long-Term Care Partnership insurance policy (405 IAC 2-3-14(d)(3); "
        "Indiana Health Coverage Programs Policy Manual § 2640.10.15.06). "
        "In Indiana, Partnership asset disregard reduces countable home "
        "equity before comparing against the federal-minimum substantial "
        "home-equity limit."
    )
    reference = (
        "https://www.law.cornell.edu/regulations/indiana/405-IAC-2-3-14",
        "https://www.in.gov/fssa/ompp/files/Medicaid_PM_2600.pdf#page=78",
    )
