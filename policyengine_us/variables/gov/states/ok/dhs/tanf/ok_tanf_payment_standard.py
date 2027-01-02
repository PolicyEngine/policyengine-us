from policyengine_us.model_api import *


class ok_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Oklahoma TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        # Appendix C-1 of July 2023, Schedules IX-A and IX-B
        "https://oklahoma.gov/content/dam/ok/en/okdhs/documents/okdhs-pdf-library/adult-and-family-services/OklahomaTANFPlan.pdf#page=26",
        # OAC 340:10-3-59(b) and (e)
        "https://www.law.cornell.edu/regulations/oklahoma/OAC-340-10-3-59",
    )
    defined_for = StateCode.OK

    def formula(spm_unit, period, parameters):
        tanf = parameters(period).gov.states.ok.dhs.tanf
        p = tanf.benefit
        unit_size = spm_unit("ok_tanf_assistance_unit_size", period)
        standard = p.payment_standard.calc(unit_size)
        # Schedule IX-B brackets backfill before July 2023, so a dated switch
        # starts the children-only standards.
        if not tanf.child_only_schedule_in_effect:
            return standard
        return where(
            spm_unit("ok_tanf_has_adult", period),
            standard,
            p.child_only_payment_standard.calc(unit_size),
        )
