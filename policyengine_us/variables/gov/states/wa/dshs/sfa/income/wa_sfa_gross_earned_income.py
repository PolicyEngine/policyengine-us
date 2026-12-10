from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.wa.dshs.tanf.income.wa_tanf_gross_earned_income import (
    school_earnings_excluded,
)
from policyengine_us.variables.gov.states.wa.dshs.wa_cash_assistance_school_status import (
    WACashAssistanceSchoolStatus,
)


class wa_sfa_gross_earned_income(Variable):
    value_type = float
    entity = SPMUnit
    label = "Washington State Family Assistance gross earned income after student exclusions"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.WA
    reference = (
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-450-0070",
        "https://app.leg.wa.gov/wac/default.aspx?cite=388-404-0005",
    )

    def formula(spm_unit, period, parameters):
        people = spm_unit.members
        age = people("wa_cash_assistance_age", period)
        status = people("wa_cash_assistance_school_status", period)
        status_values = WACashAssistanceSchoolStatus

        # The SFA pathway also accepts documented special education. With
        # annual inputs, require a full-time indicator for the earnings exclusion.
        qualifying_status = (status != status_values.UNSPECIFIED) | people(
            "is_full_time_student", period.this_year
        )
        student_pathway = people("wa_sfa_student_pathway_eligible", period)
        special_education_at_18 = (
            (age >= 18) & (age < 19) & (status == status_values.SFA_SPECIAL_EDUCATION)
        )
        sfa_only = (
            (age >= 19) & student_pathway & qualifying_status
        ) | special_education_at_18
        earnings = people("tanf_gross_earned_income", period)
        removes_additional_earnings = spm_unit.sum(sfa_only & (earnings != 0)) > 0
        excluded = school_earnings_excluded(people, period) | sfa_only
        return where(
            removes_additional_earnings,
            spm_unit.sum(where(excluded, 0, earnings)),
            spm_unit("wa_tanf_gross_earned_income", period),
        )
