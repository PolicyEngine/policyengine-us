from policyengine_us.model_api import *


class hi_tanf_standard_of_need(Variable):
    value_type = int
    entity = SPMUnit
    label = "Hawaii TANF Standard of Need"
    unit = USD
    definition_period = MONTH
    reference = (
        # HAR § 17-678-4, PDF pages 7-8.
        "https://humanservices.hawaii.gov/wp-content/uploads/2025/02/17-678_Financial-Assistance-Standards-Adopted-01-26-25.pdf#page=7",
        "https://aspe.hhs.gov/2006-hhs-poverty-guidelines",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        p = parameters(period).gov.states.hi.dhs.tanf.standard_of_need
        unit_size = where(
            spm_unit("hi_tanf_pregnancy_only", period),
            1,
            spm_unit("spm_unit_size", period),
        )
        table_size = min_(unit_size, p.table_size)
        additional_members = unit_size - table_size

        # Add the 2006 guideline increment for every member above the table
        # before rounding the monthly amount down.
        monthly_amount = (
            p.amount[table_size]
            + additional_members * p.additional_person / MONTHS_IN_YEAR
        )
        return np.floor(np.round(monthly_amount, 2))
