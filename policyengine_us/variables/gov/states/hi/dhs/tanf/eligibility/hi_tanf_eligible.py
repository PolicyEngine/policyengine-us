from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.hi.dhs.tanf._entries import is_enrolled
from policyengine_us.variables.gov.states.hi.dhs.tanf._income import (
    full_standard_of_assistance,
)


class hi_tanf_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Hawaii TANF"
    definition_period = MONTH
    reference = (
        # HAR 17-656.1-6 and 17-656.1-15(e), PDF pages 8, 18.
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/656.1.pdf#page=8",
        # HAR 17-676-54.1(a), (c) and (d), PDF pages 36-37.
        "https://humanservices.hawaii.gov/wp-content/uploads/2019/03/HAR-17-676-INCOME.pdf#page=36",
        # HAR 17-680-7 and 17-680-9, PDF pages 5-7.
        "https://humanservices.hawaii.gov/wp-content/uploads/2018/09/680.pdf#page=5",
    )
    defined_for = StateCode.HI

    def formula(spm_unit, period, parameters):
        person = spm_unit.members
        demographic_eligible = spm_unit.any(
            person("hi_tanf_child_eligible", period)
            | person("hi_tanf_pregnant_applicant", period)
        )
        immigration_eligible = spm_unit.any(
            person("hi_tanf_unit_member", period)
            & person("is_citizen_or_legal_immigrant", period.this_year)
        )
        gross_income_eligible = spm_unit("hi_tanf_gross_income_eligible", period)
        # Net income above the standard ends eligibility. Income equal to it
        # leaves a $0 payment.
        enrolled = is_enrolled(spm_unit, period)
        net_income = where(
            enrolled,
            spm_unit("hi_tanf_countable_income", period),
            spm_unit("hi_tanf_applicant_net_income", period),
        )
        # HAR 17-680-9(1): screen applicants at the full standard unless
        # their history shows they have used both full months.
        p = parameters(period).gov.states.hi.dhs.tanf.standard_of_assistance
        months = spm_unit("hi_tanf_full_months_received", period)
        standard = where(
            enrolled | (months >= p.full_months_before_reduction),
            spm_unit("hi_tanf_payment_standard", period),
            full_standard_of_assistance(
                spm_unit("hi_tanf_standard_of_need", period), p
            ),
        )
        net_income_eligible = net_income <= standard
        # NOTE: Hawaii disregards assets since April 18, 2013
        return (
            demographic_eligible
            & immigration_eligible
            & gross_income_eligible
            & net_income_eligible
        )
