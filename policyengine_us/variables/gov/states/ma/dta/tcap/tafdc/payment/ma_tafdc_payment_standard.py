from policyengine_us.model_api import *


class ma_tafdc_payment_standard(Variable):
    value_type = float
    unit = USD
    entity = SPMUnit
    label = "Massachusetts Temporary Assistance for Families with Dependent Children (TAFDC) payment standard"
    definition_period = MONTH
    reference = "https://www.law.cornell.edu/regulations/massachusetts/106-CMR-704-420"
    defined_for = StateCode.MA

    def formula(spm_unit, period, parameters):
        in_public_housing = spm_unit.household("is_in_public_housing", period)
        p = parameters(period).gov.states.ma.dta.tcap.tafdc.eligibility.income_limit
        # Per 106 CMR 704.236, a teen parent's parents and their other
        # dependents are not in the teen parent's filing unit. An unrelated
        # child is outside the unit too, unless the child is a parent or pregnant.
        left_out = spm_unit.members(
            "ma_tafdc_excluded_from_teen_parent_unit", period
        ) | ~spm_unit.members("ma_tafdc_assistance_unit_member", period)
        size = spm_unit("spm_unit_size", period)
        # Another unit's size input can leave this one at zero.
        unit_size = max_(
            0, where(size > 0, size, spm_unit.nb_persons()) - spm_unit.sum(left_out)
        )
        capped_unit_size = min_(unit_size, p.max_unit_size)
        additional_people_in_unit = max_(0, unit_size - p.max_unit_size)
        # Calculate the base income limit for non-teen parents
        ps_non_teen_parent = where(
            in_public_housing,
            p.base.public_housing.calc(capped_unit_size),
            p.base.private_housing.calc(capped_unit_size),
        )
        additional_person_ps = p.additional_person * additional_people_in_unit
        return ps_non_teen_parent + additional_person_ps
