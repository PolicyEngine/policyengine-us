from policyengine_us.model_api import *


class nc_scca_child_income_eligible(Variable):
    value_type = bool
    entity = Person
    label = "North Carolina Subsidized Child Care Assistance (SCCA) program child income eligibility"
    reference = (
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.1002.pdf",
        "http://reports.oah.state.nc.us/ncac/title%2010a%20-%20health%20and%20human%20services/chapter%2010%20-%20subsidized%20child%20care/10a%20ncac%2010%20.1007.pdf",
        "https://policies.ncdhhs.gov/wp-content/uploads/FINAL-Chapter-7-Family-definition-and-determining-income-eligibility-08-05-24.pdf#page=2",
        "https://policies.ncdhhs.gov/wp-content/uploads/Chapter-11-BLACK-CN-26-06.pdf#page=32",
    )
    definition_period = MONTH
    defined_for = StateCode.NC

    def formula(person, period, parameters):
        # The family's countable income is compared to each child's own
        # age-based FPL limit, so siblings can have different outcomes.
        family_income = person.spm_unit("nc_scca_countable_income", period)
        rounded_family_income = np.round(family_income, 2)
        fpg = person.spm_unit("spm_unit_fpg", period)
        rate = person("nc_scca_fpg_rate", period.this_year)
        allowed_max_income = np.round(fpg * rate, 2)
        return rounded_family_income < allowed_max_income

    def formula_2016_06_01(person, period, parameters):
        p = parameters(period).gov.states.nc.ncdhhs.scca.income
        family_income = person.spm_unit("nc_scca_countable_income", period)
        fpg = person.spm_unit("spm_unit_fpg", period)
        rate = person("nc_scca_fpg_rate", period.this_year)
        allowed_max_income = np.round(fpg * rate, 2)
        initial_eligible = np.round(family_income, 2) < allowed_max_income

        # 10A NCAC 10 .1002(d)(2) and .1007(b)(3), (c) keep enrolled families
        # eligible through 85% of the state median income for children of all
        # ages and special-needs statuses, both during certification and during
        # the 12-month graduated phase-out following redetermination. Published
        # SCCA charts round the 85% monthly SMI limit half-up to whole dollars.
        # Under 45 CFR 98.20(a)(2)(i) and NC CCDF Plan §2.2.4(a)(ii), 85% SMI
        # also caps initial eligibility for large families where FPL exceeds it.
        enrolled = person.spm_unit("nc_scca_enrolled", period)
        monthly_smi = person.spm_unit("nc_scca_smi", period).astype(np.float64)
        smi_limit = np.floor(np.round(monthly_smi * p.smi_limit, 2) + 0.5)
        continuing_eligible = np.round(family_income.astype(np.float64), 2) <= smi_limit
        return continuing_eligible & (enrolled | initial_eligible)
