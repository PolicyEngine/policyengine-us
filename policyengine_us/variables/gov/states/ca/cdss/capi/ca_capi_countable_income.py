from policyengine_us.model_api import *
from policyengine_us.variables.gov.states.ca.cdss.capi._ca_capi_ssi_ssp_standard import (
    ca_capi_couple_computation,
    ca_capi_eligible_couple,
    ca_capi_income_budgets,
    ca_capi_student_exclusion,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.resources.deemed._ssi_spouses import (
    _ssi_couple_total,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._annual_input import (
    annual_input,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income._ssi_countable_income import (
    ssi_countable_income,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_parent._ssi_parental_deemed_income import (
    ssi_parental_deemed_income,
)


class ca_capi_countable_income(Variable):
    value_type = float
    entity = Person
    label = "California CAPI countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CA
    # Counties apply SSI income and deeming steps under MPP 49-035.12,
    # .522, .71 and .722 (PDF pages 25, 27 and 30).
    reference = (
        "https://www.cdss.ca.gov/Portals/9/CAPI/CAPI_Regulations-Accessible.pdf#page=30"
    )

    def formula(person, period, parameters):
        supplied = annual_input(person, period, "ssi_countable_income")
        if supplied is not None:
            return supplied / MONTHS_IN_YEAR

        supplied_parent_deemed = annual_input(
            person, period, "ssi_unearned_income_deemed_from_ineligible_parent"
        )
        if supplied_parent_deemed is not None:
            parent_deemed = supplied_parent_deemed / MONTHS_IN_YEAR
        else:
            # Counties divide parental income among SSI and CAPI children.
            immigration_status = person("immigration_status", period)
            is_citizen = (
                immigration_status == immigration_status.possible_values.CITIZEN
            )
            ssi_recipient = person("is_ssi_aged_blind_disabled", period.this_year) & (
                is_citizen | person("is_ssi_qualified_noncitizen", period.this_year)
            )
            recipients = person("is_child", period.this_year) & (
                ssi_recipient | person("ca_capi_eligible_person", period.this_year)
            )
            parent_deemed = ssi_parental_deemed_income(
                person, period, parameters, recipients=recipients
            )

        # CAPI pays people who can't get SSI, so SSI's $30 limit doesn't apply.
        in_kind_support = person(
            "ssi_in_kind_support_and_maintenance_monthly_before_combined_limit", period
        )
        countable = ssi_countable_income(
            person,
            period,
            parameters,
            parent_deemed=parent_deemed,
            in_kind_support=in_kind_support,
        )
        # The general and the earned income exclusion apply once to the couple,
        # and so does the student exclusion if both are eligible spouses.
        joint = ca_capi_couple_computation(person, period)
        # MPP 49-035.522 and SI 00835.300 C.2 cap the couple's combined
        # support at one presumed maximum, even with separate SSI claims.
        p = parameters(period).gov.ssa.ssi
        cap = (
            p.amount.couple * p.income.ism.pmv_fbr_fraction
            + p.income.exclusions.general
        )
        couple_support = min_(
            _ssi_couple_total(person, period.this_year, in_kind_support), cap
        )
        student_exclusion = ca_capi_student_exclusion(
            person, period, parameters, ca_capi_eligible_couple
        )
        _, combined = ca_capi_income_budgets(
            person,
            period,
            parameters,
            couple_support / 2 + parent_deemed,
            student_exclusion,
        )
        return where(joint, combined / 2, countable)
