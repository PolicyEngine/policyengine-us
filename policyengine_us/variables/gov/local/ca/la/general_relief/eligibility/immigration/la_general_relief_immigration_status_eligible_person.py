from policyengine_us.model_api import *


def admitted_status(person, period):
    # The county admits U visa holders, whom NONIMMIGRANT cannot distinguish.
    status = person("immigration_status", period)
    statuses = status.possible_values
    excluded = (
        (status == statuses.DACA)
        | (status == statuses.TPS)
        | (status == statuses.UNDOCUMENTED)
        | (status == statuses.NONIMMIGRANT)
        | (status == statuses.ASYLUM_APPLICANT)
    )
    return ~excluded


class la_general_relief_immigration_status_eligible_person(Variable):
    value_type = bool
    entity = Person
    definition_period = YEAR
    label = "Eligible Person for the Los Angeles County General Relief based on the immigration status requirements"
    # Person has to be a resident of LA County
    defined_for = "in_la"
    reference = "https://my.dpss.lacounty.gov/public/en/home/epolicy/program/gr/residence/immigrant-eligibility-chart.html"

    def formula(person, period, parameters):
        return admitted_status(person, period) & person(
            "is_tax_unit_head_or_spouse", period
        )
