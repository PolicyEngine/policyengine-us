from policyengine_us.model_api import *


class mo_tanf_new_spouse_disregard_first_month(Variable):
    value_type = int
    entity = Person
    label = "First month of the Missouri TANF new-spouse disregard"
    documentation = (
        "The first benefit month of the once-in-a-lifetime income and asset "
        "disregard for this new spouse, as a year and month: 202601 for "
        "January 2026. Zero means none. The disregard covers that month and "
        "the five after it. Enter it as one value, not by month. It's for an "
        "active participant's marriage on or after August 28, 2015. Enter it "
        "for both spouses when both received Temporary Assistance on the "
        "marriage date. Enter assets by person, because the disregard covers "
        "only assets recorded for the new spouse."
    )
    definition_period = ETERNITY
    reference = (
        "https://revisor.mo.gov/main/OneSection.aspx?section=208.026",
        "https://dssmanuals.mo.gov/temporary-assistance-case-management/0210-015-30-22/",
    )
    defined_for = StateCode.MO
