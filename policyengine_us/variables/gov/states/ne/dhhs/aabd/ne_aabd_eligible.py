from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_living_arrangement import (
    NEAABDLivingArrangement,
)


class ne_aabd_eligible(Variable):
    value_type = bool
    entity = Person
    label = "Eligible for Nebraska Aid to the Aged, Blind, or Disabled"
    definition_period = MONTH
    defined_for = StateCode.NE
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=1",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=26",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=6",
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=126",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=1",
    )

    def formula(person, period):
        # The SSI budgeting route uses reported or computed
        # SSI receipt.
        return (person("ssi", period) > 0) | person("receives_ssi", period)

    def formula_2022_06_06(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.aabd.resource_limit
        year = period.this_year
        resources = person("ssi_countable_resources", year)
        spouse = _ssi_spouse_index(person, year)
        spouse_row = np.maximum(spouse, 0)
        arrangement = person("ne_aabd_living_arrangement", period)
        receives_waiver = arrangement == NEAABDLivingArrangement.ASSISTED_LIVING_WAIVER
        pools_resources = (spouse >= 0) & ~(
            receives_waiver | receives_waiver[spouse_row]
        )
        available_resources = resources + where(
            pools_resources, resources[spouse_row], 0
        )
        meets_resource_test = available_resources <= where(
            pools_resources, p.couple, p.individual
        )

        receives_ssi = ne_aabd_eligible.formula(person, period)
        qualifies_without_ssi = (
            person("is_ssi_aged_blind_disabled", year)
            & person("is_citizen_or_legal_immigrant", year)
            & (
                person("ne_aabd_standard_of_need", period)
                > person("ne_aabd_countable_income", period)
            )
        )
        return meets_resource_test & (receives_ssi | qualifies_without_ssi)
