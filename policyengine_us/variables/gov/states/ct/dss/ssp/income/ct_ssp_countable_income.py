from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi._combined_coverage_supplement import (
    ssi_before_combined_limit,
)
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_unearned_income_ssi_excludes import (
    spouse_unearned_income_ssi_excludes,
)


class ct_ssp_countable_income(Variable):
    value_type = float
    entity = Person
    label = "Connecticut SSP countable income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://www.ctdssmap.com/CTPortal/Information/Get/UPM#5030.10",
        "https://www.ctdssmap.com/CTPortal/Information/Get/UPM#5030.15",
        "https://portal.ct.gov/dss/-/media/departments-and-agencies/dss/upms/upm5---treatment-of-income-income-eligibility/5020_70.doc",
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html",
    )

    def formula(person, period, parameters):
        # Per UPM 5030.10/5030.15: Countable = (unearned - disregard) + (earned - disregard).
        # SSI payments are included in unearned income, as are interest and
        # dividends (UPM 5050.21 A), which SSI excludes.
        # UPM 5020.70 deems "the deemor's gross unearned income", so the
        # spouse's interest and dividends, which SSI's deemed amount leaves
        # out (20 CFR 416.1161(a)(26)), stay in.
        deemed_unearned = person(
            "ssi_unearned_income_deemed_from_ineligible_spouse_monthly", period
        ) + spouse_unearned_income_ssi_excludes(
            person, period, person("ssi_gross_unearned_income", period)
        )
        deemed_earned = person(
            "ssi_earned_income_deemed_from_ineligible_spouse_monthly", period
        )
        # UPM 5020.70 B.1 and B.2.b: a spouse's income is not deemed once "one
        # spouse has left the home and does not return", as a facility resident
        # has.
        # NOTE: A.2 still deems it for the month the spouses stop living
        # together. The model does not track that month.
        arrangement = person("ct_ssp_living_arrangement", period)
        in_facility = arrangement == arrangement.possible_values.MEDICAID_FACILITY
        total_unearned = (
            person("ssi_gross_unearned_income", period)
            + ssi_before_combined_limit(person, period, "ssi")
            + where(in_facility, 0, deemed_unearned)
        )
        # NOTE: DSS documents this protection for the Medicaid patient share
        # (UP-11-10, page 2). Applying it to the State Supplement budget is the
        # model's reading.
        p = parameters(period).gov.states.ct.dss.ssp
        protected_pension = min_(
            max_(person("ct_ssp_protected_va_pension", period), 0),
            min_(max_(person("veterans_benefits", period), 0), p.reduced_va_pension),
        )
        unearned_disregard = person("ct_ssp_unearned_income_disregard", period)
        countable_unearned = max_(
            total_unearned - in_facility * protected_pension - unearned_disregard, 0
        )

        gross_earned = person("ssi_earned_income", period) + where(
            in_facility, 0, deemed_earned
        )
        earned_disregard = person("ct_ssp_earned_income_disregard", period)
        countable_earned = max_(gross_earned - earned_disregard, 0)

        return countable_unearned + countable_earned
