from policyengine_us.model_api import *
from policyengine_us.variables.gov.ssa.ssi.eligibility.income.deemed.from_ineligible_spouse._spouse_unearned_income_ssi_excludes import (
    spouse_unearned_income_ssi_excludes,
)


class ct_ssp_gross_income(Variable):
    value_type = float
    entity = Person
    label = "Connecticut SSP gross income"
    unit = USD
    definition_period = MONTH
    defined_for = StateCode.CT
    reference = (
        "https://www.ssa.gov/policy/docs/progdesc/ssi_st_asst/2011/ct.html",
        "https://www.ctdssmap.com/CTPortal/Information/Get/UPM#4005.05",
    )

    def formula(person, period, parameters):
        # Connecticut treats spouses as financially responsible for each other,
        # so deemed income from an ineligible spouse belongs in the gross-income test.
        # UPM 5050.21 A counts interest and dividends as unearned income,
        # although SSI excludes them (20 CFR 416.1124(c)(22)).
        # UPM 5020.70 deems "the deemor's gross unearned income", so the
        # spouse's interest and dividends, which SSI's deemed amount leaves
        # out (20 CFR 416.1161(a)(26)), stay in.
        return add(
            person,
            period,
            [
                "ssi_earned_income",
                "ssi_gross_unearned_income",
                "ssi",
                "ssi_earned_income_deemed_from_ineligible_spouse_monthly",
                "ssi_unearned_income_deemed_from_ineligible_spouse_monthly",
            ],
        ) + spouse_unearned_income_ssi_excludes(
            person, period, person("ssi_gross_unearned_income", period)
        )
