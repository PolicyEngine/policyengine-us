from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.aabd._essential_person_budget import (
    all_co_residents_are_approved,
)


class ne_aabd_essential_person_budget_resources(Variable):
    value_type = float
    entity = Person
    label = "Combined countable resources in the Nebraska AABD essential person budget"
    unit = USD
    quantity_type = STOCK
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=27"
    documentation = (
        "Enter the combined available countable resources under Nebraska AABD "
        "rules on the client, including their own. The default uses modeled "
        "SSI countable resources for the client and includes co-residents only "
        "when all are approved. Supply the budget total when only some "
        "co-residents are approved or Nebraska countability differs."
    )

    def formula(person, period):
        resources = person("ssi_countable_resources", period.this_year)
        return where(
            all_co_residents_are_approved(person, period),
            person.household.sum(resources),
            resources,
        )
