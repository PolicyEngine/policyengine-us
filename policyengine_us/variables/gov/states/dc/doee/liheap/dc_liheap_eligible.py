from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.hhs_smi import liheap_smi_limit
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg


class dc_liheap_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for the DC LIHEAP"
    definition_period = YEAR
    defined_for = StateCode.DC
    reference = (
        "https://doee.dc.gov/liheap",
        # Sections 1.4 and 1.6, categorical eligibility.
        "https://liheapch.acf.gov/docs/2025/state-plans/DC_Plan_2025.pdf#page=5",
        "https://liheapch.acf.gov/docs/2026/state-plans/DC_Plan_2026.pdf#page=5",
        "https://liheapch.acf.gov/docs/2027/state-plans/DC_Plan_2027.pdf#page=5",
        # FY2026 federal amounts
        "https://acf.gov/sites/default/files/documents/ocs/COMM_LIHEAP_IM2025-02_SMIStateTable_Att4.pdf#page=1",
        "https://www.law.cornell.edu/uscode/text/42/8624",
    )

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.hhs.liheap
        p_dc = parameters(period).gov.states.dc.doee.liheap
        income = spm_unit("dc_liheap_countable_income", period)
        size = spm_unit("spm_unit_size", period)
        state = spm_unit.household("state_code_str", period)
        # HHS's 60% state median income amounts, rounded down by household
        # size, match DOEE's published limits (FY2026: $80,869 for two people).
        smi_limit = liheap_smi_limit(size, state, p.smi_limit, period, parameters)
        # 42 U.S.C. 8624(b)(2)(B) bars excluding a household on income below 110%
        # of the poverty guideline. The 60% SMI limit falls below that floor from
        # household size 34 to 39 in 2022 to 2024.
        state_group = spm_unit.household("state_group_str", period)
        guideline = fpg(
            size, state_group, period, parameters, year_lag=p_dc.fpg_year_lag
        )
        floor = np.round(guideline * p.fpg_floor, 2)
        income_eligible = (income <= smi_limit) | (income < floor)
        # FY2026 plan section 1.6: "A household where at least one member of the
        # household receives a SNAP, TANF, or SSI benefit is categorically
        # eligible for LIHEAP payment assistance." The FY2025, FY2026 and
        # FY2027 plans all answer yes for heating in section 1.4. Annual
        # receipt stands in for receipt at application.
        person = spm_unit.members
        receives_ssi = spm_unit.any(
            (person("ssi", period) > 0) | (add(person, period, ["receives_ssi"]) > 0)
        )
        categorical = receives_ssi | (add(spm_unit, period, ["snap", "tanf"]) > 0)
        return income_eligible | categorical
