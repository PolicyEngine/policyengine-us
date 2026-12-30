from policyengine_us.model_api import *


class de_tanf_payment_standard(Variable):
    value_type = float
    entity = SPMUnit
    label = "Delaware TANF payment standard"
    unit = USD
    definition_period = MONTH
    reference = (
        "https://www.law.cornell.edu/regulations/delaware/16-Del-Admin-Code-SS-4000-4008",
        "https://dhss.delaware.gov/dss/tanf/",
    )
    defined_for = StateCode.DE

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.de.dhss.tanf.payment_standard
        # DSSM 4010 pays only the mother in the due month.
        couple = spm_unit("de_tanf_due_month_couple", period)
        unit_size = where(couple, 1, spm_unit("spm_unit_size", period))
        capped_unit_size = min_(unit_size, p.max_unit_size)
        base_amount = p.amount[capped_unit_size]
        # Add the per-person amount for each person beyond max_unit_size
        additional_persons = max_(unit_size - p.max_unit_size, 0)
        additional_amount = additional_persons * p.additional_person
        return base_amount + additional_amount
