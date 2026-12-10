from policyengine_us.model_api import *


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

    def formula(person, period):
        # Per 469 NAC 3-006.01A1, AABD-PMT fills the gap between the state
        # standard of need and the federal SSI benefit rate. NE's parameters
        # store the FULL standard of need (e.g., $1,236/mo for Assisted
        # Living 2021), so the formula subtracts the federal SSI rate to
        # arrive at the state supplement portion.
        #
        # 469 NAC 3-006.01A enumerates a closed list of "available net income"
        # to subtract before the FBR: (a) non-spouse Essential Person income,
        # (b) VA Aid & Attendance, (c) income allocated from another
        # assistance unit, (d) residual ineligible-spouse income not used by
        # SSI's deeming formula. We don't track any of these at the moment,
        # so the budgetary-need offset is zero in the model.
        standard_of_need = person("ne_aabd_standard_of_need", period)
        federal_ssi = person("ssi_amount_if_eligible", period)
        return max_(0, standard_of_need - federal_ssi)

    def formula_2022_06_06(person, period):
        receives_ssi = (person("ssi", period) > 0) | person("receives_ssi", period)
        non_ssi_payment = max_(
            0,
            person("ne_aabd_standard_of_need", period)
            - person("ne_aabd_countable_income", period),
        )
        return where(receives_ssi, ne_aabd.formula(person, period), non_ssi_payment)
