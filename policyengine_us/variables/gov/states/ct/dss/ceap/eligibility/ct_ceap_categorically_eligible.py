from policyengine_us.model_api import *


class ct_ceap_categorically_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Categorically eligible for Connecticut CEAP"
    definition_period = YEAR
    defined_for = StateCode.CT
    # PDF pages 6-7,11
    reference = "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/winter-heating-assistance/09012026/ffy-27-liheap-allocation-plan.pdf#page=6"

    def formula(spm_unit, period, parameters):
        # The plan asks who is participating in a program. The application month
        # is not an input, so receipt in any month of the year counts.
        # Refugee Cash Assistance and means-tested VA receipt are unavailable;
        # generic veterans_benefits does not establish VA eligibility.
        person = spm_unit.members
        member = person("ct_ceap_household_member", period)
        ssi = spm_unit.sum(member * person("ssi", period))
        # Remove SSP attributable to members outside the household from the
        # household receipt, preserving a supplied household SSP total. The
        # floor stops a supplied total below the excluded members' SSP from
        # cancelling other receipt.
        excluded_ssp = spm_unit.sum(~member * person("ct_ssp_person", period))
        ssp = max_(spm_unit("ct_ssp", period) - excluded_ssp, 0)
        reported_ssi = spm_unit.any(
            member & any_month(person, period, ["receives_ssi"])
        )
        receipt = (add(spm_unit, period, ["snap", "tanf"]) + ssi + ssp > 0) | (
            reported_ssi
        )
        heat_in_rent = spm_unit("heat_expense_included_in_rent", period)
        return receipt & ~heat_in_rent
