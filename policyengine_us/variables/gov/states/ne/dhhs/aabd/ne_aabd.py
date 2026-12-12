from policyengine_us.model_api import *


class ne_aabd(Variable):
    value_type = float
    entity = Person
    label = "Nebraska Aid to the Aged, Blind, or Disabled"
    unit = USD
    definition_period = MONTH
    defined_for = "ne_aabd_eligible"
    reference = (
        "https://rules.nebraska.gov/api/fileStorage/GetAsByteArray/chapter-pdfs/469%20NAC%203%20%2806-06-2022%29.pdf/1681#page=7",
        # PDF pages 125-126
        "https://dhhs.ne.gov/Documents/Title-469-Complete.pdf#page=125",
        "https://dhhs.ne.gov/Documents/469-000-211.pdf",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ne.pdf#page=1",
    )

    def formula(person, period):
        # Per 469 NAC 3-006.01A1, AABD-PMT fills the gap between the state
        # standard of need and the federal SSI benefit rate. NE's parameters
        # store the FULL standard of need (e.g., $1,236/mo for Assisted
        # Living 2021), so the formula subtracts the federal SSI rate to
        # arrive at the state supplement portion.
        standard_of_need = person("ne_aabd_standard_of_need", period)
        federal_ssi = person("ssi_amount_if_eligible", period)

        # 469 NAC 3-004.01(A)(i)(4) counts an ineligible spouse's income
        # after allocations when SSI leaves it out under the deeming threshold.
        spouse_income_after_allocations = add(
            person,
            period,
            [
                "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
            ],
        )
        deeming_applies = person("is_ssi_spousal_deeming_applies_monthly", period)
        unused_spouse_income = where(
            deeming_applies, 0, spouse_income_after_allocations
        )
        return max_(0, standard_of_need - unused_spouse_income - federal_ssi)
