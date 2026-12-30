from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ne.dhhs.aabd._essential import (
    extra_income,
    legacy_payment,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd._spouse import spouse_offset
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_eligible import (
    ssi_budget,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_countable_income import (
    annual_countable_cents,
)
from policyengine_us.variables.gov.states.ne.dhhs.aabd.ne_aabd_standard_of_need import (
    annual_need_cents,
)


class ne_aabd(Variable):
    value_type = float
    entity = Person
    label = "Nebraska Aid to the Aged, Blind, or Disabled"
    unit = USD
    definition_period = MONTH
    defined_for = "ne_aabd_eligible"
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf#page=6",
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=126",
        "https://dhhs.ne.gov/Documents/469-000-211.pdf",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=1",
    )

    def formula(person, period, parameters):
        # Per 469 NAC 3-006.01A1, AABD-PMT fills the gap between the state
        # standard of need and the federal SSI benefit rate. NE's parameters
        # store the FULL standard of need (e.g., $1,236/mo for Assisted
        # Living 2021), so the formula subtracts the federal SSI rate to
        # arrive at the state supplement portion.
        standard_of_need = person("ne_aabd_standard_of_need", period)
        federal_ssi = person("ssi_amount_if_eligible_before_combined_limit", period)
        # 469 NAC 3-006.01A(1)(d) and 3-006.01A1 (July 8, 2014).
        # The first documented standard is January 2015.
        if period.start.year >= 2015:
            standard_of_need = standard_of_need - spouse_offset(person, period)
        return max_(0, standard_of_need - federal_ssi)

    def formula_2021_01_01(person, period, parameters):
        need = annual_need_cents(person, period, parameters)
        federal = person("ssi_amount_if_eligible_before_combined_limit", period)
        available = spouse_offset(person, period) + extra_income(
            person, period, parameters
        )
        supplement = legacy_payment(
            person,
            period,
            parameters,
            need / (100 * MONTHS_IN_YEAR) - available - federal,
            federal,
        )
        state = (need - annual_countable_cents(person, period, parameters)) / (
            100 * MONTHS_IN_YEAR
        )
        return max_(0, where(ssi_budget(person, period, parameters), supplement, state))
