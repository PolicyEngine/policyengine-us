from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_spouse_index,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_living_arrangement import (
    NEAABDLivingArrangement,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd._budget import (
    liquid_cents,
    resources,
    cents,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd._essential import extra_resources
from policyengine_us.variables.gov.states.ne.dhhs.aabd._spouse import separate_budget
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_countable_income import (
    annual_countable_cents,
    earnings,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_standard_of_need import (
    gross_need,
)


def ssi_budget(person, period, parameters):
    receipt = ne_aabd_eligible.formula(person, period)
    # A float32 sum just above the federal limit can wrongly suppress
    # computed SSI. Recover the state route for an otherwise payable single.
    year = period.this_year
    federal = parameters(period).gov.ssa.ssi
    limit = federal.eligibility.resources.limit.individual
    raw = person("ssi_countable_resources", year)
    boundary = (raw > limit) & (
        liquid_cents(person, year, parameters) <= np.floor(limit * 100)
    )
    if not np.any(boundary) or federal.abolish_ssi:
        return receipt
    status = person("immigration_status", year)
    return receipt | (
        boundary
        & (_ssi_spouse_index(person, year) < 0)
        & (person("ssi_resources_deemed_from_ineligible_parent", period) == 0)
        & person("is_ssi_aged_blind_disabled", year)
        & (
            (status == status.possible_values.CITIZEN)
            | person("is_ssi_qualified_noncitizen", year)
        )
        & person("takes_up_ssi_if_eligible", year)
        & (
            person("ssi_countable_income_monthly", period)
            < person("ssi_amount_if_eligible", period)
        )
    )


def _ne_aabd_meets_non_ssi_conditions(person, period):
    year = period.this_year
    # 469 NAC 2-010.01(B)(vi)(3) requires an SSI application. An explicit
    # decision to forgo payable SSI cannot qualify for the state-only budget.
    declines_payable_ssi = person("ne_aabd_refuses_ssi", period) & (
        person("ssi_if_takes_up", period) > 0
    )
    return (
        person("is_ssi_aged_blind_disabled", year)
        & person("is_citizen_or_legal_immigrant", year)
        & ~declines_payable_ssi
        & (~person("is_incarcerated", period) | person("ne_aabd_hospitalized", period))
        & ~separate_budget(person, period)
        & (
            (period.start.date.isoformat() >= "2022-06-06")
            | (earnings(person, period) == 0)
        )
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
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%202%20%2806-06-2022%29.pdf#page=39",
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=6",
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=126",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=1",
    )

    def formula(person, period):
        # The SSI budgeting route uses reported or computed
        # SSI receipt.
        return (person("ssi", period) > 0) | person("receives_ssi", period)

    def formula_2021_01_01(person, period, parameters):
        p = parameters(period).gov.states.ne.dhhs.aabd.resource_limit
        year = period.this_year
        balances = cents(resources(person, period, parameters))
        spouse = _ssi_spouse_index(person, year)
        spouse_row = np.maximum(spouse, 0)
        arrangement = person("ne_aabd_living_arrangement", period)
        receives_waiver = arrangement == NEAABDLivingArrangement.ASSISTED_LIVING_WAIVER
        pools_resources = (spouse >= 0) & ~(
            receives_waiver | receives_waiver[spouse_row]
        )
        count, extra, increment = extra_resources(person, period, parameters)
        available = (
            balances + where(pools_resources, balances[spouse_row], 0) + cents(extra)
        )
        size = 1 + pools_resources.astype(int) + count
        limit = where(size > 1, p.couple, p.individual) + max_(0, size - 2) * increment
        meets_resource_test = available <= np.floor(limit * 100)

        candidate = _ne_aabd_meets_non_ssi_conditions(person, period)
        need = gross_need(person, period, parameters)
        income = annual_countable_cents(person, period, parameters)
        # Half-counted earnings and a couple split can leave quarter cents.
        below_need = income * 4 < np.ceil(need * MONTHS_IN_YEAR * 400)
        return meets_resource_test & (
            ssi_budget(person, period, parameters) | (candidate & below_need)
        )
