from policyengine_us.model_api import *


class snap_emergency_allotment(Variable):
    value_type = float
    entity = SPMUnit
    definition_period = MONTH
    documentation = "SNAP emergency allotment"
    label = "SNAP emergency allotment"
    reference = (
        "https://uscode.house.gov/us/usc/t7/s2017/#a",
        # Public Law 116-127, section 2302(a)(1).
        "https://www.govinfo.gov/content/pkg/PLAW-116publ127/pdf/PLAW-116publ127.pdf#page=12",
        # FNS questions and answers of May 20, 2021: questions 18 to 20 (page 5)
        # and question 15 (page 4).
        "https://web.archive.org/web/20251117084029/https://fns-prod.azureedge.us/sites/default/files/resource-files/EA%20QAs_5_20_2021_FINAL.pdf#page=5",
    )
    unit = USD

    def formula(spm_unit, period, parameters):
        # Save time by only recalculating the EA parameters for each month,
        # rather than the whole parameter tree for each month.
        p = parameters.gov.usda.snap.emergency_allotment(period)
        if not p.allowed:
            return 0
        # Federal SNAP rules are defined in U.S.C Title 7, Chapter 51, which also
        # defines state powers to modify the rules.
        eligible = spm_unit("is_snap_eligible", period)
        max_allotment = spm_unit("snap_max_allotment", period)
        normal_allotment = spm_unit("snap_normal_allotment", period)
        # A household whose income leaves it no benefit is not participating and
        # gets no emergency allotment. Benefits are paid in whole dollars, so
        # less than $1 is no benefit. No state supplements a zero benefit.
        participating = eligible & (normal_allotment >= 1)
        # FNS leaves a state supplement out of the base benefit (question 15).
        # Maryland still paid its supplement in March 2020. A regular benefit
        # entered as an input counts as federal, all of it, unless it equals the
        # calculated one, which can't be told apart from no entry.
        calculated = spm_unit("snap_allotment_before_eligibility", period)
        federal_allotment = where(
            normal_allotment == calculated,
            spm_unit("snap_federal_allotment_before_eligibility", period),
            normal_allotment,
        )
        # Calculate emergency allotment, which brings participating households to
        # the maximum.
        state = spm_unit.household("state_code", period)
        ea_in_effect = p.in_effect[state]
        ea_minimum = p.minimum
        ea_amount_if_in_effect = max_(ea_minimum, max_allotment - federal_allotment)
        return participating * ea_in_effect * ea_amount_if_in_effect
