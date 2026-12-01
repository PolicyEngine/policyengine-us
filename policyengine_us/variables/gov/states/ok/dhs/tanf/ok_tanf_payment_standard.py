from policyengine_us.model_api import *


class ok_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        # OAC 340:10-3-26(7), Register printed page 1439.
        "https://oklahoma.gov/content/dam/ok/en/omma/content/rulemaking-process/rules/Register_Volume-42_Issue-20.pdf#page=561",
        # Appendix C-1, July 2023, Schedule IX.A and IX.B.
        "https://www.oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=26",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.ok.dhs.tanf.benefit
        unit_size = spm_unit("spm_unit_size", period)
        return p.payment_standard.calc(unit_size)

    def formula_2023_07_01(spm_unit, period, parameters):
        benefit = parameters(period).gov.states.ok.dhs.tanf.benefit
        unit_size = spm_unit("ok_tanf_assistance_unit_size", period)
        has_adult = spm_unit.any(spm_unit.members("ok_tanf_is_payable_adult", period))
        return where(
            has_adult,
            benefit.payment_standard.calc(unit_size),
            benefit.child_only_payment_standard.calc(unit_size),
        )
