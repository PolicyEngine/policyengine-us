from policyengine_us.model_api import *
from policyengine_us.variables.gov.hhs.tax_unit_fpg import fpg
from policyengine_us.variables.gov.states.nv.dwss.ccdp.eligibility._nv_ccdp_income import (
    nv_ccdp_income_limit,
    nv_ccdp_ordinary_monthly_income,
)


class nv_ccdp_income_eligible(Variable):
    value_type = bool
    entity = SPMUnit
    label = "Eligible for Nevada CCDP based on income"
    definition_period = MONTH
    defined_for = StateCode.NV
    reference = (
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/CC_PT_06-25_ANNUAL_INCOME_CHANGES_10.02.2025.pdf#page=1",
        "https://dwss.nv.gov/uploadedFiles/dwssnvgov/content/Care/CC%20PT%2007-23%20Annual%20Income%20Ceiling%20Increase%20(Public%20Distribution).pdf#page=1",
        # PDF pages 50-51
        "https://dwss.nv.gov/uploadedFiles/dwssnvgov/content/Care/Amended%20State%20Plan.pdf#page=50",
        "https://www.dss.nv.gov/siteassets/dwss.nv.gov/content/care/Child_Care_Manual_July_2024.pdf#page=75",
        "https://dwss.nv.gov/uploadedFiles/dwssnvgov/content/Home/Features/2022-2024%20Child%20Care%20PrePrint%20Draft(1).pdf#page=45",
        # PDF pages 1-2
        "https://nwlc.org/wp-content/uploads/2020/02/nevada-childcare-subsidy2019_v1.pdf#page=1",
    )

    def formula(spm_unit, period, parameters):
        # MS 316 compares rounded monthly income with the chart for the
        # ordinary household. nv_ccdp_protective_care_income_eligible applies
        # the same SMI chart separately to each placement from July 2024.
        countable_income = nv_ccdp_ordinary_monthly_income(spm_unit, period, parameters)
        monthly_smi = spm_unit("nv_ccdp_smi", period)
        income_limit = nv_ccdp_income_limit(spm_unit, period, parameters, monthly_smi)
        fpg_intake = parameters(period).gov.states.nv.dwss.ccdp.income.fpg_intake
        if fpg_intake.in_effect:
            # From October 2018 through June 2022 most new applicants faced 130% of
            # the poverty guideline. Nevada took up each year's guideline on October 1,
            # and the draft FFY 2022-2024 plan prints the October 2020 limits as the
            # nearest dollar ($1,868 a month for two, from $1,867.67).
            # NWLC reports that homeless families and those with a child in
            # foster care or protective services still qualified at 85% of SMI.
            # Families in contracted slots or wrap-around care did too, but
            # we don't track those at the moment.
            year = period.start.year
            program_year = year if period.start.month >= 10 else year - 1
            size = spm_unit("spm_unit_size", period.this_year)
            state_group = spm_unit.household("state_group_str", period.this_year)
            monthly_fpg = (
                fpg(size, state_group, f"{program_year}-10-01", parameters)
                / MONTHS_IN_YEAR
            )
            fpg_limit = np.floor(np.round(monthly_fpg * fpg_intake.rate, 2) + 0.5)
            person = spm_unit.members
            in_protective_care = person("nv_ccdp_eligible_child", period) & (
                person("is_in_foster_care", period)
                | person("receives_or_needs_protective_services", period.this_year)
            )
            is_homeless = spm_unit.household("is_homeless", period.this_year)
            enrolled = spm_unit("nv_ccdp_enrolled", period)
            keeps_smi_limit = enrolled | spm_unit.any(in_protective_care) | is_homeless
            income_limit = where(keeps_smi_limit, income_limit, fpg_limit)
        return countable_income <= income_limit
